"""Akibat perubahan data toko (Draf Teknis 0.1 hlm. 5, 9 & 11), dalam transaksi yang sama.

Stok baru (`apply_stock_change`):
1. Pertanyaan data terbuka untuk toko+SKU itu ditandai terjawab. Tugas yang menunggunya ditutup
   (`CLOSED`, `SUPERSEDED_BY_NEW_DATA`; hasilnya tidak dipakai) dan tugas baru diantrekan.
2. Tugas aktif yang pesanan jangkarnya memakai stok itu diganti dengan cara yang sama.
3. Usulan terbuka yang dihitung dari snapshot toko+SKU itu menjadi `STALE`.

Perubahan pesanan (`apply_order_change`): tugas aktif pesanan itu diganti, dan usulan terbuka
yang memuatnya menjadi `STALE`.

Usulan `STALE` melepas penahanannya dan pesanan jangkarnya dianalisis ulang.
Pemanggil wajib sudah mengunci baris yang diubah dan yang melakukan commit.
"""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import ColumnElement, and_, or_, select, update
from sqlalchemy.orm import Session

from app.models.entities import (
    AgentJob,
    InputRequest,
    Order,
    Proposal,
    SimulationRun,
    Slot,
    StockSnapshot,
)
from app.services.analysis_jobs import ACTIVE_STATUSES, enqueue_analysis
from app.services.common import utc_now
from app.services.proposal_state import SYSTEM_ACTOR, record_audit, release_holds

OPEN_PROPOSAL_STATES = ("DRAFT", "PENDING", "READY")
SUPERSEDED_CODE = "SUPERSEDED_BY_NEW_DATA"

# (order_id jangkar, tujuan) yang perlu dianalisis ulang.
Requeue = set[tuple[str, str]]


def _lock_jobs(db: Session, condition: ColumnElement[bool]) -> list[AgentJob]:
    """Kunci tugas dalam urutan ID agar dua penulis tidak saling mengunci."""
    return list(
        db.scalars(select(AgentJob).where(condition).order_by(AgentJob.id).with_for_update())
    )


def _supersede(job: AgentJob, requeue: Requeue) -> None:
    job.status = "CLOSED"
    job.result_code = SUPERSEDED_CODE
    job.lease_until = None
    requeue.add((job.order_id, job.goal))


def _replace_jobs(db: Session, jobs: list[AgentJob]) -> Requeue:
    """Tugas yang masih aktif dihitung dari data lama: tutup dan antrekan penggantinya."""
    requeue: Requeue = set()
    for job in jobs:
        if job.status in ACTIVE_STATUSES:
            _supersede(job, requeue)
    db.flush()
    return requeue


def _answer_input_requests(db: Session, store_id: str, sku: str) -> Requeue:
    rows = db.execute(
        select(InputRequest, AgentJob)
        .join(AgentJob, InputRequest.job_id == AgentJob.id)
        .join(Order, AgentJob.order_id == Order.id)
        .where(
            InputRequest.store_id == store_id,
            InputRequest.answered_at.is_(None),
            Order.sku == sku,
        )
        .order_by(AgentJob.id)
        .with_for_update(of=[AgentJob, InputRequest])
    ).all()
    now = utc_now()
    requeue: Requeue = set()
    for request, job in rows:
        request.answered_at = now
        if job.status == "WAITING_INPUT":
            _supersede(job, requeue)
    # Tugas lama harus sudah keluar dari indeks tugas aktif sebelum tugas baru disisipkan.
    db.flush()
    return requeue


def _stale_proposals(
    db: Session, involves: Callable[[dict[str, str]], bool], trace_id: str
) -> Requeue:
    """`involves` menerima `simulation_runs.snapshot_ids`, berbentuk {order_id: snapshot_id}."""
    rows = db.execute(
        select(Proposal.id, SimulationRun.snapshot_ids, AgentJob.order_id, AgentJob.goal)
        .join(SimulationRun, Proposal.run_id == SimulationRun.id)
        .join(AgentJob, SimulationRun.job_id == AgentJob.id)
        .where(Proposal.state.in_(OPEN_PROPOSAL_STATES))
    ).all()
    affected = {row.id: row for row in rows if involves(row.snapshot_ids)}
    if not affected:
        return set()

    stale_ids = db.scalars(
        update(Proposal)
        .where(Proposal.id.in_(affected), Proposal.state.in_(OPEN_PROPOSAL_STATES))
        .values(state="STALE")
        .returning(Proposal.id)
    ).all()
    release_holds(db, stale_ids)
    for proposal_id in stale_ids:
        record_audit(
            db,
            trace_id=trace_id,
            actor_id=SYSTEM_ACTOR,
            action="PROPOSAL_STALE",
            proposal_id=proposal_id,
            after={"reason_code": "SOURCE_DATA_CHANGED"},
        )
    return {(affected[pid].order_id, affected[pid].goal) for pid in stale_ids}


def _enqueue_again(db: Session, requeue: Requeue, trace_id: str) -> None:
    for order_id, goal in sorted(requeue):
        row = db.execute(
            select(Order, Slot).join(Slot, Order.slot_id == Slot.id).where(Order.id == order_id)
        ).one()
        enqueue_analysis(db, row.Order, row.Slot, goal, trace_id)


def apply_stock_change(db: Session, store_id: str, sku: str, trace_id: str) -> None:
    asked = (
        select(InputRequest.job_id)
        .join(AgentJob, InputRequest.job_id == AgentJob.id)
        .join(Order, AgentJob.order_id == Order.id)
        .where(InputRequest.store_id == store_id, InputRequest.answered_at.is_(None), Order.sku == sku)
    )
    own_orders = select(Order.id).where(Order.store_id == store_id, Order.sku == sku)
    anchored = and_(AgentJob.status.in_(ACTIVE_STATUSES), AgentJob.order_id.in_(own_orders))
    # Semua tugas terdampak dikunci sekaligus sebelum diubah.
    jobs = _lock_jobs(db, or_(AgentJob.id.in_(asked), anchored))
    requeue = _answer_input_requests(db, store_id, sku)
    own_order_ids = set(db.scalars(own_orders))
    requeue |= _replace_jobs(db, [job for job in jobs if job.order_id in own_order_ids])
    snapshot_ids = set(
        db.scalars(
            select(StockSnapshot.id).where(StockSnapshot.store_id == store_id, StockSnapshot.sku == sku)
        )
    )
    requeue |= _stale_proposals(db, lambda used: bool(snapshot_ids & set(used.values())), trace_id)
    _enqueue_again(db, requeue, trace_id)


def apply_order_change(db: Session, order_id: str, trace_id: str) -> None:
    anchored = and_(AgentJob.status.in_(ACTIVE_STATUSES), AgentJob.order_id == order_id)
    requeue = _replace_jobs(db, _lock_jobs(db, anchored))
    requeue |= _stale_proposals(db, lambda used: order_id in used, trace_id)
    _enqueue_again(db, requeue, trace_id)
