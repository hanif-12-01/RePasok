"""Persetujuan tiga pihak: publikasi, keputusan toko, pengesahan, dan riwayat (Draf hlm. 9).

Urutan kunci, sama dengan penulis stok dan pesanan agar tidak saling mengunci:
`stock_heads` (FOR SHARE) -> `orders` menurut ID -> `slots` menurut ID -> `proposals`.
Model tidak dipanggil di sini; kelayakan dan simulasi dihitung ulang dari data terkunci.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import Select, func, or_, select, text, tuple_
from sqlalchemy.orm import Session

from app.agent.executor import INACTIVE_ORDER_STATUSES
from app.agent.sql_store import delivery_slot, order_record, stock_state
from app.api.errors import ApiError, not_found
from app.config import get_settings
from app.domain.eligibility import check_pair_eligibility
from app.domain.simulation import simulate_pair
from app.domain.types import SwapClass
from app.domain.versioning import (
    StockFreshnessError,
    compute_input_version,
    compute_proposal_expires_at,
    validate_stock_freshness,
)
from app.models.entities import (
    AgentJob,
    AuditEvent,
    Decision,
    Hold,
    Order,
    Proposal,
    SimulationRun,
    Slot,
    StockHead,
    StockSnapshot,
)
from app.schemas.contracts import (
    ProposalAssignment,
    ProposalCommitResponse,
    ProposalDecisionResponse,
    ProposalHistoryEvent,
    ProposalHistoryResponse,
    ProposalListItem,
    ProposalListResponse,
    ProposalSummaryResponse,
    ScheduleChange,
)
from app.services.analysis_jobs import enqueue_analysis
from app.services.auth import SessionActor
from app.services.common import local_date, new_id, utc_now
from app.services.data_changes import apply_order_change
from app.services.idempotency_store import PersistThenFail
from app.services.proposal_state import (
    SYSTEM_ACTOR,
    active_hold_owners,
    expire_due,
    record_audit,
    release_holds,
)
from app.services.views import as_utc

# Daftar usulan memuat paling banyak sekian baris terbaru.
LIST_LIMIT = 50

# Kode galat untuk usulan yang sudah tidak bisa diubah.
_CLOSED_STATES = {
    "STALE": (409, "PROPOSAL_STALE", "Data sumber sudah berubah; usulan ini tidak berlaku lagi."),
    "EXPIRED": (410, "PROPOSAL_EXPIRED", "Batas waktu usulan sudah lewat."),
    "REJECTED": (409, "PROPOSAL_REJECTED", "Usulan sudah ditolak."),
    "COMMITTED": (409, "PROPOSAL_ALREADY_COMMITTED", "Pertukaran sudah disahkan."),
}
_ACTOR_ROLES = {
    "PROPOSAL_PUBLISHED": "DISTRIBUTOR",
    "PROPOSAL_COMMITTED": "DISTRIBUTOR",
    "STORE_DECISION": "STORE",
}


@dataclass
class _Case:
    proposal: Proposal
    run: SimulationRun
    job: AgentJob
    order_ids: tuple[str, str]  # urutan A, B pada simulasi
    orders: dict[str, Order]
    slots: dict[str, Slot]  # per ID pesanan

    @property
    def store_ids(self) -> set[str]:
        return {order.store_id for order in self.orders.values()}


def _error(state: str) -> ApiError:
    return ApiError(*_CLOSED_STATES[state])


def _visible(case: _Case, actor: SessionActor) -> bool:
    if len(case.orders) != 2 or any(s.distributor_id != actor.distributor_id for s in case.slots.values()):
        return False
    # Toko hanya melihat usulan yang sudah diterbitkan dan mengundangnya.
    return actor.role != "STORE" or (
        actor.store_id in case.store_ids and case.proposal.published_at is not None
    )


def _load_cases(db: Session, actor: SessionActor, query: Select) -> list[_Case]:
    """Muat usulan hasil `query` (Proposal, SimulationRun, AgentJob) yang boleh dilihat pemanggil."""
    rows = db.execute(query).all()
    order_ids = {order_id for _, run, _ in rows for order_id in run.pair_ids["order_ids"]}
    pairs = {
        order.id: (order, slot)
        for order, slot in db.execute(
            select(Order, Slot).join(Slot, Order.slot_id == Slot.id).where(Order.id.in_(order_ids))
        )
    }
    cases = []
    for proposal, run, job in rows:
        order_a, order_b = run.pair_ids["order_ids"]
        found = {o: pairs[o] for o in (order_a, order_b) if o in pairs}
        case = _Case(
            proposal=proposal,
            run=run,
            job=job,
            order_ids=(order_a, order_b),
            orders={o: order for o, (order, _) in found.items()},
            slots={o: slot for o, (_, slot) in found.items()},
        )
        if _visible(case, actor):
            cases.append(case)
    return cases


def _case_query() -> Select:
    return (
        select(Proposal, SimulationRun, AgentJob)
        .join(SimulationRun, Proposal.run_id == SimulationRun.id)
        .join(AgentJob, SimulationRun.job_id == AgentJob.id)
    )


def _find_case(db: Session, actor: SessionActor, proposal_id: str) -> _Case:
    """Muat usulan sesuai lingkup pemanggil; di luar lingkup dijawab 404."""
    cases = _load_cases(db, actor, _case_query().where(Proposal.id == proposal_id))
    if not cases:
        raise not_found()
    return cases[0]


def _lock_proposal(db: Session, proposal_id: str) -> Proposal:
    return db.scalars(
        select(Proposal)
        .where(Proposal.id == proposal_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()


def _lock_case(db: Session, case: _Case) -> None:
    """Kunci semua sumber pertukaran lalu baca ulang nilainya."""
    store_sku = [(o.store_id, o.sku) for o in case.orders.values()]
    db.execute(
        select(StockHead.id)
        .where(tuple_(StockHead.store_id, StockHead.sku).in_(store_sku))
        .order_by(StockHead.id)
        .with_for_update(read=True)
    )
    # FOR NO KEY UPDATE: tetap mengizinkan tugas analisis baru merujuk pesanan ini.
    orders = db.scalars(
        select(Order)
        .where(Order.id.in_(case.order_ids))
        .order_by(Order.id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    ).all()
    case.orders = {order.id: order for order in orders}
    slots = {
        slot.id: slot
        for slot in db.scalars(
            select(Slot)
            .where(Slot.id.in_([o.slot_id for o in orders]))
            .order_by(Slot.id)
            .with_for_update(read=True)
            .execution_options(populate_existing=True)
        )
    }
    case.slots = {order.id: slots[order.slot_id] for order in orders}
    case.proposal = _lock_proposal(db, case.proposal.id)


def _require_revision(proposal: Proposal, revision: int) -> None:
    if proposal.revision != revision:
        raise ApiError(409, "VERSION_CONFLICT", "Usulan sudah berubah. Muat ulang data terbaru.")


def _expire_or_continue(db: Session, proposal_id: str, trace_id: str) -> None:
    if expire_due(db, [proposal_id], trace_id):
        raise PersistThenFail(_error("EXPIRED"))


def _revalidation_problem(
    db: Session, case: _Case, now: datetime
) -> tuple[str | None, dict[str, StockSnapshot]]:
    """Hitung ulang dari data terkunci. Mengembalikan kode masalah, atau None bila masih sah."""
    settings = get_settings()
    base_date = local_date(now, settings.default_timezone)
    snapshots: dict[str, StockSnapshot] = {}
    for order_id in case.order_ids:
        order = case.orders[order_id]
        snapshot = db.scalars(
            select(StockSnapshot)
            .join(StockHead, StockHead.current_snapshot_id == StockSnapshot.id)
            .where(StockHead.store_id == order.store_id, StockHead.sku == order.sku)
        ).first()
        if snapshot is None:
            return "STOCK_MISSING", snapshots
        if snapshot.unit != order.unit:
            return "STOCK_UNIT_MISMATCH", snapshots
        try:
            validate_stock_freshness(snapshot.measured_at, now)
        except StockFreshnessError as exc:
            return exc.code, snapshots
        snapshots[order_id] = snapshot
        deliveries = db.scalar(
            select(func.count())
            .select_from(Order)
            .where(
                Order.store_id == order.store_id,
                Order.sku == order.sku,
                func.upper(Order.status).not_in(INACTIVE_ORDER_STATUSES),
            )
        )
        if deliveries > 1:
            return "MULTIPLE_DELIVERIES_FOR_STORE_SKU", snapshots

    a, b = (order_record(case.orders[o]) for o in case.order_ids)
    slot_a, slot_b = (delivery_slot(case.slots[o]) for o in case.order_ids)
    snap_a, snap_b = (snapshots[o] for o in case.order_ids)
    version = compute_input_version(
        a.order_id, a.revision, slot_a.revision, snap_a.id,
        b.order_id, b.revision, slot_b.revision, snap_b.id,
        base_date, settings.policy_version,
    )
    if version != case.run.input_version:
        return "INPUT_CHANGED", snapshots
    check = check_pair_eligibility(a, slot_a, b, slot_b, base_date, now_utc=now)
    if not check.eligible:
        return check.reason_codes[0], snapshots
    result = simulate_pair(
        a, slot_a, stock_state(snap_a),
        b, slot_b, stock_state(snap_b),
        base_date, settings.policy_version, version,
    )
    if result.swap_class != SwapClass.PASS:
        return result.reason_code or "NOT_SAFE", snapshots
    return None, snapshots


def _fail_as_stale(db: Session, case: _Case, reason: str, trace_id: str) -> None:
    """Tandai STALE, lepaskan penahanan, antrekan pencarian ulang, lalu tolak."""
    case.proposal.state = "STALE"
    release_holds(db, [case.proposal.id])
    record_audit(
        db,
        trace_id=trace_id,
        actor_id=SYSTEM_ACTOR,
        action="PROPOSAL_STALE",
        proposal_id=case.proposal.id,
        after={"reason_code": reason},
    )
    db.flush()
    anchor_id = case.job.order_id
    anchor = db.get(Order, anchor_id)
    enqueue_analysis(db, anchor, db.get(Slot, anchor.slot_id), case.job.goal, trace_id)
    raise PersistThenFail(_error("STALE"))


def _decisions(db: Session, proposal: Proposal) -> dict[str, str]:
    rows = db.execute(
        select(Decision.party_id, Decision.choice).where(
            Decision.proposal_id == proposal.id, Decision.revision == proposal.revision
        )
    ).all()
    return {row.party_id: row.choice for row in rows}


# --- tampilan per peran ---------------------------------------------------


def _side(case: _Case, order_id: str) -> str:
    return "store_a" if order_id == case.order_ids[0] else "store_b"


def _eta(case: _Case, schedule: str, order_id: str) -> date:
    """Tanggal dari hasil simulasi tersimpan, jadi tidak berubah setelah slot ditukar."""
    metrics = case.run.metrics
    side = _side(case, order_id)
    delay_key = "delay_a_days" if side == "store_a" else "delay_b_days"
    on_time = next(s for s in metrics[schedule] if s[delay_key] == 0)
    arrival = next(day["day_index"] for day in on_time[side]["days"] if day["arrivals"] > 0)
    return date.fromisoformat(metrics["base_date"]) + timedelta(days=arrival - 1)


def _projection(case: _Case, schedule: str, order_id: str) -> list[dict[str, Any]]:
    """Proyeksi toko itu sendiri: tepat waktu dan terlambat satu hari."""
    side = _side(case, order_id)
    delay_key = "delay_a_days" if side == "store_a" else "delay_b_days"
    by_delay = {
        scenario[delay_key]: {
            "late_days": scenario[delay_key],
            **{k: scenario[side][k] for k in ("total_shortage", "peak_excess", "ending_stock", "safe")},
        }
        for scenario in case.run.metrics[schedule]
    }
    return [by_delay[delay] for delay in sorted(by_delay)]


def _impact(db: Session, actor: SessionActor, case: _Case) -> dict[str, Any]:
    decisions = _decisions(db, case.proposal)

    def schedule(order_id: str) -> dict[str, Any]:
        return {
            "order_id": order_id,
            "current_eta_date": _eta(case, "baseline", order_id).isoformat(),
            "proposed_eta_date": _eta(case, "proposed", order_id).isoformat(),
        }

    if actor.role == "DISTRIBUTOR":
        # Tanpa angka stok: rincian stok hanya untuk toko pemiliknya.
        return {
            "orders": [
                {
                    **schedule(order_id),
                    "store_id": case.orders[order_id].store_id,
                    "decision": decisions.get(case.orders[order_id].store_id),
                }
                for order_id in case.order_ids
            ],
            "job_id": case.job.id,
            "swap_class": case.run.swap_class,
            "reason_code": case.run.metrics.get("reason_code"),
            "cost_change_idr": 0,
        }

    own_id = next(o for o in case.order_ids if case.orders[o].store_id == actor.store_id)
    own = case.orders[own_id]
    return {
        **schedule(own_id),
        "sku": own.sku,
        "qty": own.qty,
        "unit": own.unit,
        "cost_change_idr": 0,
        "my_choice": decisions.get(actor.store_id),
        "projection": {
            name: _projection(case, name, own_id) for name in ("baseline", "proposed")
        },
    }


def _summary(db: Session, actor: SessionActor, case: _Case) -> ProposalSummaryResponse:
    proposal = case.proposal
    return ProposalSummaryResponse(
        proposal_id=proposal.id,
        revision=proposal.revision,
        state=proposal.state,
        expires_at=as_utc(proposal.expires_at) if proposal.expires_at else None,
        my_impact=_impact(db, actor, case),
    )


# --- aksi -----------------------------------------------------------------


def get_proposal(db: Session, actor: SessionActor, proposal_id: str, trace_id: str) -> ProposalSummaryResponse:
    _find_case(db, actor, proposal_id)
    if expire_due(db, [proposal_id], trace_id):
        db.commit()
    return _summary(db, actor, _find_case(db, actor, proposal_id))


def list_proposals(db: Session, actor: SessionActor, trace_id: str) -> ProposalListResponse:
    own = select(Order.id).join(Slot, Order.slot_id == Slot.id).where(
        Slot.distributor_id == actor.distributor_id
    )
    if actor.role == "STORE":
        own = own.where(Order.store_id == actor.store_id)
    own_ids = db.scalars(own).all()
    if not own_ids:
        return ProposalListResponse(items=[])
    pair = SimulationRun.pair_ids["order_ids"]
    query = (
        _case_query()
        .where(or_(*(pair.contains([order_id]) for order_id in own_ids)))
        .order_by(Proposal.created_at.desc(), Proposal.id)
        .limit(LIST_LIMIT)
    )
    if actor.role == "STORE":
        query = query.where(Proposal.published_at.is_not(None))
    cases = _load_cases(db, actor, query)
    if expire_due(db, [case.proposal.id for case in cases], trace_id):
        db.commit()
        cases = _load_cases(db, actor, query)
    return ProposalListResponse(
        items=[
            ProposalListItem(
                **_summary(db, actor, case).model_dump(),
                published_at=as_utc(case.proposal.published_at) if case.proposal.published_at else None,
            )
            for case in cases
        ]
    )


def publish_proposal(
    db: Session, actor: SessionActor, proposal_id: str, revision: int, trace_id: str
) -> ProposalSummaryResponse:
    case = _find_case(db, actor, proposal_id)
    _lock_case(db, case)
    proposal = case.proposal
    if proposal.state in _CLOSED_STATES:
        raise _error(proposal.state)
    if proposal.state != "DRAFT":
        raise ApiError(409, "PROPOSAL_NOT_DRAFT", "Usulan sudah diterbitkan.")
    _require_revision(proposal, revision)

    now = utc_now()
    problem, snapshots = _revalidation_problem(db, case, now)
    if problem:
        _fail_as_stale(db, case, problem, trace_id)

    holders = active_hold_owners(db, case.order_ids)
    if holders - expire_due(db, holders, trace_id):
        raise ApiError(409, "ORDER_ON_HOLD", "Salah satu pesanan sedang ditahan usulan lain.")
    for order_id in case.order_ids:
        db.add(Hold(id=new_id("hold"), order_id=order_id, proposal_id=proposal.id, active=True, created_at=now))

    order_a, order_b = case.order_ids
    proposal.state = "PENDING"
    proposal.published_at = now
    proposal.expires_at = compute_proposal_expires_at(
        case.slots[order_a].cutoff_at,
        case.slots[order_b].cutoff_at,
        snapshots[order_a].measured_at,
        snapshots[order_b].measured_at,
        now,
        get_settings().default_timezone,
    )
    record_audit(
        db,
        trace_id=trace_id,
        actor_id=actor.user_id,
        action="PROPOSAL_PUBLISHED",
        proposal_id=proposal.id,
        after={"revision": proposal.revision},
    )
    db.flush()
    return _summary(db, actor, case)


def record_store_decision(
    db: Session,
    actor: SessionActor,
    proposal_id: str,
    revision: int,
    choice: str,
    trace_id: str,
) -> ProposalDecisionResponse:
    case = _find_case(db, actor, proposal_id)
    proposal = _lock_proposal(db, proposal_id)
    _expire_or_continue(db, proposal_id, trace_id)
    if proposal.state in _CLOSED_STATES:
        raise _error(proposal.state)
    _require_revision(proposal, revision)
    if actor.store_id in _decisions(db, proposal):
        raise ApiError(409, "ALREADY_DECIDED", "Toko Anda sudah memberi keputusan untuk revisi ini.")

    db.add(
        Decision(
            id=new_id("dec"),
            proposal_id=proposal_id,
            revision=revision,
            party_id=actor.store_id,
            choice=choice,
            decided_at=utc_now(),
            actor_id=actor.user_id,
        )
    )
    db.flush()
    record_audit(
        db,
        trace_id=trace_id,
        actor_id=actor.user_id,
        action="STORE_DECISION",
        proposal_id=proposal_id,
        after={"store_id": actor.store_id, "choice": choice},
    )
    if choice == "REJECT":
        proposal.state = "REJECTED"
        release_holds(db, [proposal_id])
        # Peristiwa terpisah agar toko lain tahu hasilnya tanpa tahu siapa yang menolak.
        record_audit(
            db,
            trace_id=trace_id,
            actor_id=SYSTEM_ACTOR,
            action="PROPOSAL_REJECTED",
            proposal_id=proposal_id,
        )
    elif case.store_ids <= {party for party, c in _decisions(db, proposal).items() if c == "APPROVE"}:
        proposal.state = "READY"
    db.flush()
    return ProposalDecisionResponse(
        proposal_id=proposal_id, revision=revision, state=proposal.state, my_choice=choice
    )


def commit_proposal(
    db: Session, actor: SessionActor, proposal_id: str, revision: int, trace_id: str
) -> ProposalCommitResponse:
    case = _find_case(db, actor, proposal_id)
    _lock_case(db, case)
    proposal = case.proposal
    _expire_or_continue(db, proposal_id, trace_id)
    if proposal.state in _CLOSED_STATES:
        raise _error(proposal.state)
    _require_revision(proposal, revision)

    # Status saja tidak cukup: periksa kedua persetujuan dan kedua penahanan.
    approved = {party for party, c in _decisions(db, proposal).items() if c == "APPROVE"}
    held: Collection[str] = set(
        db.scalars(select(Hold.order_id).where(Hold.proposal_id == proposal_id, Hold.active.is_(True)))
    )
    if proposal.state != "READY" or not case.store_ids <= approved or held != set(case.order_ids):
        raise ApiError(409, "PROPOSAL_NOT_READY", "Usulan belum disetujui kedua toko.")

    problem, _ = _revalidation_problem(db, case, utc_now())
    if problem:
        _fail_as_stale(db, case, problem, trace_id)

    first, second = (case.orders[o] for o in sorted(case.order_ids))
    before = {o: case.slots[o].eta_date.isoformat() for o in case.order_ids}
    first_slot, second_slot = first.slot_id, second.slot_id
    db.execute(text("SET CONSTRAINTS uq_orders_slot_id DEFERRED"))
    first.slot_id = second_slot
    first.revision += 1
    db.flush()
    second.slot_id = first_slot
    second.revision += 1
    db.flush()

    new_slots = {order.id: db.get(Slot, order.slot_id) for order in (first, second)}
    proposal.state = "COMMITTED"
    release_holds(db, [proposal_id])
    db.add(
        Decision(
            id=new_id("dec"),
            proposal_id=proposal_id,
            revision=revision,
            party_id=actor.distributor_id,
            choice="APPROVE",
            decided_at=utc_now(),
            actor_id=actor.user_id,
        )
    )
    record_audit(
        db,
        trace_id=trace_id,
        actor_id=actor.user_id,
        action="PROPOSAL_COMMITTED",
        proposal_id=proposal_id,
        before=before,
        after={o: slot.eta_date.isoformat() for o, slot in new_slots.items()},
    )
    db.flush()
    # Tugas dan usulan lain yang dihitung dari jadwal lama tidak berlaku lagi.
    for order_id in sorted(case.order_ids):
        apply_order_change(db, order_id, trace_id)

    return ProposalCommitResponse(
        proposal_id=proposal_id,
        revision=revision,
        state="COMMITTED",
        assignments=[
            ProposalAssignment(order_id=o, slot_id=new_slots[o].id, eta_date=new_slots[o].eta_date)
            for o in case.order_ids
        ],
    )


def get_history(db: Session, actor: SessionActor, proposal_id: str, trace_id: str) -> ProposalHistoryResponse:
    _find_case(db, actor, proposal_id)
    if expire_due(db, [proposal_id], trace_id):
        db.commit()
    case = _find_case(db, actor, proposal_id)
    own_orders = {o for o, order in case.orders.items() if order.store_id == actor.store_id}

    events: list[ProposalHistoryEvent] = []
    rows = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.subject == proposal_id)
        .order_by(AuditEvent.occurred_at, AuditEvent.id)
    )
    for row in rows:
        after = row.after or {}
        store_view = actor.role == "STORE"
        if store_view and row.action == "STORE_DECISION" and after.get("store_id") != actor.store_id:
            continue
        changes = []
        if row.action == "PROPOSAL_COMMITTED":
            changes = [
                ScheduleChange(order_id=o, from_eta_date=row.before[o], to_eta_date=after[o])
                for o in sorted(after)
                if not store_view or o in own_orders
            ]
        events.append(
            ProposalHistoryEvent(
                occurred_at=as_utc(row.occurred_at),
                action=row.action,
                actor_role=_ACTOR_ROLES.get(row.action, "SYSTEM"),
                store_id=after.get("store_id"),
                choice=after.get("choice"),
                # Alasan teknis bisa memuat keadaan stok toko lain.
                reason_code=None if store_view else after.get("reason_code"),
                changes=changes,
            )
        )
    return ProposalHistoryResponse(proposal_id=proposal_id, state=case.proposal.state, events=events)
