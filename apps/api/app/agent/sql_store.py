"""`AgentStore` di PostgreSQL untuk role least-privilege `repasok_worker`.

Hak yang dibutuhkan (diuji di `tests/integration/test_agent_sql_store.py`):
- SELECT: orders, slots, stock_heads, stock_snapshots, holds, proposals,
  simulation_runs, agent_jobs, agent_events.
- INSERT: agent_events, simulation_runs, proposals, input_requests.
- UPDATE (status, attempts, lease_until, proposal_id, result_code): agent_jobs.
- SELECT, INSERT, UPDATE: worker_status (tanda hidup).
- UPDATE (updated_at): stock_heads — tidak pernah ditulis; PostgreSQL mensyaratkan
  hak UPDATE untuk `SELECT ... FOR SHARE`, yang menyerialkan penulisan draf
  dengan perubahan stok (penulis stok mengunci baris yang sama).

Tidak ada hak tulis pada `orders` atau `slots`. Perubahan status/jadwal pesanan yang
terjadi tepat saat draf ditulis tidak dikunci; penerbitan dan pengesahan wajib
memvalidasi ulang.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import datetime, timedelta

from sqlalchemy import Engine, and_, func, insert, or_, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.agent import constants as c
from app.agent.ports import (
    CaseData,
    EventRecord,
    InputRequest,
    JobLease,
    JobRecord,
    LeaseLost,
    OrderBundle,
    SimulationRunRecord,
    StaleData,
)
from app.domain.types import DeliverySlot, OrderRecord, StockState
from app.models import entities as m
from app.services.common import local_date, new_id, utc_now
from app.services.job_versioning import compute_order_input_version

CREATED_BY = "agent-worker"


def _job(row: m.AgentJob) -> JobRecord:
    return JobRecord(
        job_id=row.id,
        order_id=row.order_id,
        goal=row.goal,
        input_version=row.input_version,
        status=row.status,
        attempts=row.attempts,
        lease_until=row.lease_until,
        trace_id=row.trace_id,
        created_at=row.created_at,
        proposal_id=row.proposal_id,
        result_code=row.result_code,
    )


def order_record(row: m.Order) -> OrderRecord:
    return OrderRecord(
        order_id=row.id,
        store_id=row.store_id,
        sku=row.sku,
        qty=row.qty,
        unit=row.unit,
        slot_id=row.slot_id,
        status=row.status,
        revision=row.revision,
        opt_in=row.opt_in,
        earliest=row.earliest,
        latest=row.latest,
    )


def delivery_slot(row: m.Slot) -> DeliverySlot:
    return DeliverySlot(
        slot_id=row.id,
        distributor_id=row.distributor_id,
        route_id=row.route_id,
        service=row.service,
        eta_date=row.eta_date,
        cutoff_at=row.cutoff_at,
        cost_idr=row.cost_idr,
        revision=row.revision,
    )


def stock_state(row: m.StockSnapshot) -> StockState:
    return StockState(
        store_id=row.store_id,
        sku=row.sku,
        snapshot_id=row.id,
        available=row.available,
        capacity=row.capacity,
        daily_demand=row.daily_demand,
        measured_at=row.measured_at,
        revision=row.revision,
    )


def _bundle(
    order: m.Order, slot: m.Slot, snapshot: m.StockSnapshot | None, held: set[str]
) -> OrderBundle:
    stock, issue = None, None
    if snapshot is not None and snapshot.unit != order.unit:
        # Tidak ada tabel konversi yang disetujui: stok beda satuan tidak dipakai.
        issue = "STOCK_UNIT_MISMATCH"
    elif snapshot is not None:
        stock = stock_state(snapshot)
    return OrderBundle(
        order=order_record(order),
        slot=delivery_slot(slot),
        stock=stock,
        on_hold=order.id in held,
        stock_issue=issue,
    )


class SqlAgentStore:
    def __init__(self, engine: Engine, *, timezone_name: str, policy_version: str) -> None:
        self._engine = engine
        self.timezone_name = timezone_name
        self.policy_version = policy_version

    def _session(self) -> Session:
        return Session(self._engine, expire_on_commit=False)

    # --- tanda hidup ----------------------------------------------------------

    def heartbeat(self, now_utc: datetime, model_mode: str) -> None:
        statement = pg_insert(m.WorkerStatus).values(id="agent", model_mode=model_mode, seen_at=now_utc)
        with self._session() as db, db.begin():
            db.execute(
                statement.on_conflict_do_update(
                    index_elements=["id"], set_={"model_mode": model_mode, "seen_at": now_utc}
                )
            )

    # --- antrean --------------------------------------------------------------

    def claim_job(
        self, now_utc: datetime, lease_seconds: int, max_recovery_attempts: int
    ) -> JobRecord | None:
        claimable = or_(
            m.AgentJob.status == c.JOB_STATUS_QUEUED,
            and_(m.AgentJob.status == c.JOB_STATUS_RUNNING, m.AgentJob.lease_until <= now_utc),
        )
        with self._session() as db, db.begin():
            while True:
                row = db.scalars(
                    select(m.AgentJob)
                    .where(claimable)
                    .order_by(m.AgentJob.created_at, m.AgentJob.id)
                    .limit(1)
                    .with_for_update(skip_locked=True)
                ).first()
                if row is None:
                    return None
                if row.status == c.JOB_STATUS_RUNNING and row.attempts > max_recovery_attempts:
                    row.status = c.JOB_STATUS_FAILED
                    row.result_code = "RECOVERY_EXHAUSTED"
                    row.lease_until = None
                    db.flush()
                    continue
                row.status = c.JOB_STATUS_RUNNING
                row.attempts += 1
                row.lease_until = now_utc + timedelta(seconds=lease_seconds)
                db.flush()
                return _job(row)

    def get_job(self, job_id: str) -> JobRecord | None:
        with self._session() as db:
            row = db.get(m.AgentJob, job_id)
            return _job(row) if row else None

    # --- baca -----------------------------------------------------------------

    def load_case(self, order_id: str, now_utc: datetime) -> CaseData | None:
        with self._session() as db, db.begin():
            # Satu potret konsisten untuk seluruh SELECT.
            db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
            return self._load_case(db, order_id, now_utc)

    def _load_case(self, db: Session, order_id: str, now_utc: datetime) -> CaseData | None:
        found = db.execute(
            select(m.Order, m.Slot)
            .join(m.Slot, m.Order.slot_id == m.Slot.id)
            .where(m.Order.id == order_id)
        ).first()
        if found is None:
            return None
        anchor, anchor_slot = found
        rows = db.execute(
            select(m.Order, m.Slot)
            .join(m.Slot, m.Order.slot_id == m.Slot.id)
            .where(m.Order.sku == anchor.sku)
            .order_by(m.Order.id)
        ).all()
        snapshots = {
            snapshot.store_id: snapshot
            for snapshot in db.scalars(
                select(m.StockSnapshot)
                .join(m.StockHead, m.StockHead.current_snapshot_id == m.StockSnapshot.id)
                .where(m.StockHead.sku == anchor.sku)
            )
        }
        # Penahanan yang sudah lewat waktu diabaikan walau API belum menandainya EXPIRED.
        held = set(
            db.scalars(
                select(m.Hold.order_id)
                .join(m.Proposal, m.Hold.proposal_id == m.Proposal.id)
                .where(
                    m.Hold.active.is_(True),
                    or_(m.Proposal.expires_at.is_(None), m.Proposal.expires_at > now_utc),
                )
            )
        )
        bundles = tuple(
            _bundle(order, slot, snapshots.get(order.store_id), held) for order, slot in rows
        )
        return CaseData(
            anchor_order_id=anchor.id,
            anchor_version=compute_order_input_version(
                db,
                anchor,
                anchor_slot,
                local_date(now_utc, self.timezone_name),
                self.policy_version,
            ),
            timezone_name=self.timezone_name,
            orders=bundles,
            rejected_partner_order_ids=self._rejected_partners(db, anchor.id, bundles),
        )

    @staticmethod
    def _rejected_partners(
        db: Session, anchor_id: str, bundles: Sequence[OrderBundle]
    ) -> frozenset[str]:
        """Pasangan yang ditolak untuk jadwal yang masih sama (revisi pesanan & slot)."""
        current = {b.order.order_id: (b.order.revision, b.slot.revision) for b in bundles}
        rows = db.execute(
            select(m.SimulationRun.pair_ids, m.SimulationRun.slot_versions)
            .join(m.Proposal, m.Proposal.run_id == m.SimulationRun.id)
            .where(m.Proposal.state == "REJECTED")
        ).all()
        rejected: set[str] = set()
        for pair_ids, slot_versions in rows:
            order_ids = pair_ids.get("order_ids", [])
            if anchor_id not in order_ids:
                continue
            revisions = pair_ids.get("order_revisions", {})
            unchanged = all(
                current.get(o) == (revisions.get(o), slot_versions.get(o)) for o in order_ids
            )
            # Baris tanpa catatan revisi dianggap masih berlaku (hormati penolakan).
            if unchanged or not revisions:
                rejected.update(o for o in order_ids if o != anchor_id)
        return frozenset(rejected)

    def list_events(self, job_id: str) -> Sequence[EventRecord]:
        with self._session() as db:
            rows = db.scalars(
                select(m.AgentEvent)
                .where(m.AgentEvent.job_id == job_id)
                .order_by(m.AgentEvent.seq)
            )
            return tuple(
                EventRecord(
                    seq=e.seq,
                    stage=e.stage,
                    input_version=e.input_version,
                    tool=e.tool,
                    result_code=e.result_code,
                    payload=e.payload_redacted,
                    occurred_at=e.occurred_at,
                )
                for e in rows
            )

    # --- tulis (semua dipagari) -----------------------------------------------

    @staticmethod
    def _lock_job(db: Session, lease: JobLease, *, running: bool) -> m.AgentJob:
        job = db.scalars(
            select(m.AgentJob).where(m.AgentJob.id == lease.job_id).with_for_update()
        ).first()
        if job is None or job.attempts != lease.attempt:
            raise LeaseLost(lease.job_id)
        if running and job.status != c.JOB_STATUS_RUNNING:
            raise LeaseLost(lease.job_id)
        return job

    @staticmethod
    def _transition(db: Session, lease: JobLease, **values: object) -> None:
        """UPDATE bersyarat: tugas yang dibatalkan/diambil alih tidak pernah ditimpa."""
        changed = db.execute(
            update(m.AgentJob)
            .where(
                m.AgentJob.id == lease.job_id,
                m.AgentJob.attempts == lease.attempt,
                m.AgentJob.status == c.JOB_STATUS_RUNNING,
            )
            .values(lease_until=None, **values)
            .execution_options(synchronize_session=False)
        ).rowcount
        if changed != 1:
            raise LeaseLost(lease.job_id)

    def record_event(self, lease: JobLease, event: EventRecord) -> None:
        with self._session() as db, db.begin():
            self._lock_job(db, lease, running=False)
            db.execute(
                insert(m.AgentEvent).values(
                    id=new_id("evt"),
                    job_id=lease.job_id,
                    seq=event.seq,
                    stage=event.stage,
                    input_version=event.input_version,
                    tool=event.tool,
                    result_code=event.result_code,
                    payload_redacted=event.payload,
                    occurred_at=event.occurred_at,
                )
            )

    def save_simulation_run(self, lease: JobLease, run: SimulationRunRecord) -> None:
        with self._session() as db, db.begin():
            self._lock_job(db, lease, running=True)
            db.execute(
                insert(m.SimulationRun).values(
                    id=run.run_id,
                    job_id=lease.job_id,
                    pair_ids={
                        "order_ids": [run.order_a_id, run.order_b_id],
                        "order_revisions": run.order_revisions,
                    },
                    snapshot_ids=run.snapshot_ids,
                    slot_versions=run.slot_versions,
                    policy_version=run.policy_version,
                    input_version=run.input_version,
                    metrics={
                        **run.metrics,
                        "base_date": run.base_date,
                        "reason_code": run.reason_code,
                    },
                    swap_class=run.swap_class,
                    created_at=run.created_at,
                )
            )

    def create_draft_once(
        self,
        lease: JobLease,
        run_id: str,
        now_utc: datetime,
        verify: Callable[[CaseData], bool],
    ) -> str:
        with self._session() as db, db.begin():
            run = db.get(m.SimulationRun, run_id)
            if run is None or run.job_id != lease.job_id:
                raise ValueError("run_id bukan milik tugas ini.")

            # Urutan kunci sama dengan penulis stok: stock_heads dulu, lalu agent_jobs.
            stores = db.execute(
                select(m.Order.store_id, m.Order.sku).where(
                    m.Order.id.in_(run.pair_ids["order_ids"])
                )
            ).all()
            db.execute(
                select(m.StockHead.id)
                .where(
                    tuple_(m.StockHead.store_id, m.StockHead.sku).in_(
                        [(row.store_id, row.sku) for row in stores]
                    )
                )
                .order_by(m.StockHead.id)
                .with_for_update(read=True)
            )
            # Cegah dua draf untuk versi pasangan yang sama dari dua tugas berbeda.
            db.execute(select(func.pg_advisory_xact_lock(func.hashtext(run.input_version))))

            job = self._lock_job(db, lease, running=False)
            if job.proposal_id:
                return job.proposal_id
            if job.status != c.JOB_STATUS_RUNNING:
                raise LeaseLost(lease.job_id)

            # Dibaca setelah kunci didapat, jadi melihat perubahan yang baru di-commit.
            case = self._load_case(db, job.order_id, now_utc)
            if case is None or not verify(case):
                raise StaleData(run_id)

            proposal_id = db.scalar(
                select(m.Proposal.id)
                .join(m.SimulationRun, m.Proposal.run_id == m.SimulationRun.id)
                .where(
                    m.Proposal.state == "DRAFT",
                    m.SimulationRun.input_version == run.input_version,
                )
                .limit(1)
            )
            if proposal_id is None:
                proposal_id = new_id("prop")
                db.execute(
                    insert(m.Proposal).values(
                        id=proposal_id,
                        run_id=run_id,
                        revision=1,
                        state="DRAFT",
                        created_by=CREATED_BY,
                        created_at=now_utc,
                    )
                )
            self._transition(
                db,
                lease,
                status=c.JOB_STATUS_COMPLETED,
                proposal_id=proposal_id,
                result_code="DRAFT_CREATED",
            )
            return proposal_id

    def request_input(self, lease: JobLease, requests: Sequence[InputRequest]) -> None:
        with self._session() as db, db.begin():
            self._transition(
                db, lease, status=c.JOB_STATUS_WAITING_INPUT, result_code="INPUT_REQUESTED"
            )
            now = utc_now()
            for request in requests:
                db.execute(
                    insert(m.InputRequest).values(
                        id=new_id("ask"),
                        job_id=lease.job_id,
                        store_id=request.store_id,
                        field=request.field,
                        reason_code=request.reason_code,
                        created_at=now,
                    )
                )

    def close_case(self, lease: JobLease, reason_code: str) -> None:
        self.finish_job(lease, c.JOB_STATUS_CLOSED, reason_code)

    def finish_job(self, lease: JobLease, status: str, result_code: str) -> None:
        with self._session() as db, db.begin():
            self._transition(db, lease, status=status, result_code=result_code)
