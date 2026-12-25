"""`AgentStore` di memori untuk tes. Bukan untuk produksi dan tidak aman-thread."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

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
from app.services.idempotency import hash_request_payload


def anchor_version(
    order: OrderRecord,
    slot: DeliverySlot,
    snapshot_id: str | None,
    local_base_date: date,
    policy_version: str,
) -> str:
    """Tiruan `services.job_versioning.compute_order_input_version` tanpa database.

    Kesetaraannya dijaga oleh tes di `test_agent_executor.py`.
    """
    digest = hash_request_payload(
        {
            "order_id": order.order_id,
            "order_revision": order.revision,
            "slot_id": slot.slot_id,
            "slot_revision": slot.revision,
            "snapshot_id": snapshot_id,
            "local_base_date": local_base_date.isoformat(),
            "policy_version": policy_version,
        }
    )
    return f"o1:{digest}"


@dataclass(frozen=True)
class DraftRecord:
    proposal_id: str
    job_id: str
    run_id: str
    state: str
    created_at: datetime


class InMemoryAgentStore:
    def __init__(
        self, timezone_name: str = "Asia/Makassar", policy_version: str = "v0.1-draft"
    ) -> None:
        self.timezone_name = timezone_name
        self.policy_version = policy_version
        self.orders: dict[str, OrderRecord] = {}
        self.slots: dict[str, DeliverySlot] = {}
        self.stocks: dict[tuple[str, str], StockState] = {}
        self.held_order_ids: set[str] = set()
        self.rejected_pairs: set[frozenset[str]] = set()
        self.jobs: dict[str, JobRecord] = {}
        self.events: dict[str, list[EventRecord]] = {}
        self.runs: dict[str, SimulationRunRecord] = {}
        self.drafts: dict[str, DraftRecord] = {}
        self.input_requests: dict[str, tuple[InputRequest, ...]] = {}
        self._snapshot_seq = 0

    # --- penyiapan data tes ---------------------------------------------------

    def add_order(self, order: OrderRecord, slot: DeliverySlot) -> None:
        self.orders[order.order_id] = order
        self.slots[slot.slot_id] = slot

    def heartbeat(self, now_utc: datetime, model_mode: str) -> None:
        self.last_heartbeat = (now_utc, model_mode)

    def set_stock(
        self,
        store_id: str,
        sku: str,
        *,
        available: int,
        capacity: int,
        daily_demand: int,
        measured_at: datetime,
    ) -> StockState:
        previous = self.stocks.get((store_id, sku))
        self._snapshot_seq += 1
        stock = StockState(
            store_id=store_id,
            sku=sku,
            snapshot_id=f"snap-{self._snapshot_seq}",
            available=available,
            capacity=capacity,
            daily_demand=daily_demand,
            measured_at=measured_at,
            revision=(previous.revision + 1) if previous else 1,
        )
        self.stocks[(store_id, sku)] = stock
        return stock

    def _bundle(self, order: OrderRecord) -> OrderBundle:
        return OrderBundle(
            order=order,
            slot=self.slots[order.slot_id],
            stock=self.stocks.get((order.store_id, order.sku)),
            on_hold=order.order_id in self.held_order_ids,
        )

    def _anchor_version(self, bundle: OrderBundle, now_utc: datetime) -> str:
        return anchor_version(
            bundle.order,
            bundle.slot,
            bundle.stock.snapshot_id if bundle.stock else None,
            now_utc.astimezone(ZoneInfo(self.timezone_name)).date(),
            self.policy_version,
        )

    def create_job(
        self, job_id: str, order_id: str, now_utc: datetime, goal: str = "FIND_SAFE_SWAP"
    ) -> JobRecord:
        bundle = self._bundle(self.orders[order_id])
        job = JobRecord(
            job_id=job_id,
            order_id=order_id,
            goal=goal,
            input_version=self._anchor_version(bundle, now_utc),
            status=c.JOB_STATUS_QUEUED,
            attempts=0,
            lease_until=None,
            trace_id=f"trace-{job_id}",
            created_at=now_utc,
        )
        self.jobs[job_id] = job
        return job

    def cancel_job(self, job_id: str) -> None:
        self.jobs[job_id] = replace(
            self.jobs[job_id], status=c.JOB_STATUS_CANCELLED, lease_until=None
        )

    # --- AgentStore -----------------------------------------------------------

    def claim_job(
        self, now_utc: datetime, lease_seconds: int, max_recovery_attempts: int
    ) -> JobRecord | None:
        for job in sorted(self.jobs.values(), key=lambda j: (j.created_at, j.job_id)):
            expired = (
                job.status == c.JOB_STATUS_RUNNING
                and job.lease_until is not None
                and job.lease_until <= now_utc
            )
            if job.status != c.JOB_STATUS_QUEUED and not expired:
                continue
            if expired and job.attempts > max_recovery_attempts:
                self.jobs[job.job_id] = replace(
                    job,
                    status=c.JOB_STATUS_FAILED,
                    result_code="RECOVERY_EXHAUSTED",
                    lease_until=None,
                )
                continue
            claimed = replace(
                job,
                status=c.JOB_STATUS_RUNNING,
                attempts=job.attempts + 1,
                lease_until=now_utc + timedelta(seconds=lease_seconds),
            )
            self.jobs[job.job_id] = claimed
            return claimed
        return None

    def get_job(self, job_id: str) -> JobRecord | None:
        return self.jobs.get(job_id)

    def load_case(self, order_id: str, now_utc: datetime) -> CaseData | None:
        anchor = self.orders.get(order_id)
        if anchor is None:
            return None
        anchor_bundle = self._bundle(anchor)
        rejected = frozenset(
            other
            for pair in self.rejected_pairs
            if order_id in pair
            for other in pair
            if other != order_id
        )
        return CaseData(
            anchor_order_id=order_id,
            anchor_version=self._anchor_version(anchor_bundle, now_utc),
            timezone_name=self.timezone_name,
            orders=tuple(self._bundle(o) for o in self.orders.values() if o.sku == anchor.sku),
            rejected_partner_order_ids=rejected,
        )

    def list_events(self, job_id: str) -> Sequence[EventRecord]:
        return tuple(self.events.get(job_id, ()))

    def _fence(self, lease: JobLease, *, running: bool) -> JobRecord:
        job = self.jobs.get(lease.job_id)
        if job is None or job.attempts != lease.attempt:
            raise LeaseLost(lease.job_id)
        if running and job.status != c.JOB_STATUS_RUNNING:
            raise LeaseLost(lease.job_id)
        return job

    def record_event(self, lease: JobLease, event: EventRecord) -> None:
        self._fence(lease, running=False)
        events = self.events.setdefault(lease.job_id, [])
        if any(existing.seq == event.seq for existing in events):
            raise ValueError(f"seq ganda pada tugas {lease.job_id}: {event.seq}")
        events.append(event)

    def save_simulation_run(self, lease: JobLease, run: SimulationRunRecord) -> None:
        self._fence(lease, running=True)
        if run.run_id in self.runs:
            raise ValueError("Hasil simulasi tidak boleh ditimpa.")
        self.runs[run.run_id] = run

    def create_draft_once(
        self,
        lease: JobLease,
        run_id: str,
        now_utc: datetime,
        verify: Callable[[CaseData], bool],
    ) -> str:
        job = self.jobs.get(lease.job_id)
        if job is not None and job.attempts == lease.attempt and job.proposal_id:
            return job.proposal_id
        job = self._fence(lease, running=True)
        run = self.runs[run_id]
        if run.job_id != lease.job_id:
            raise ValueError("run_id bukan milik tugas ini.")
        case = self.load_case(job.order_id, now_utc)
        if case is None or not verify(case):
            raise StaleData(run_id)
        existing = next(
            (
                d
                for d in self.drafts.values()
                if d.state == "DRAFT" and self.runs[d.run_id].input_version == run.input_version
            ),
            None,
        )
        if existing is None:
            existing = DraftRecord(
                proposal_id=f"prop-{len(self.drafts) + 1}",
                job_id=lease.job_id,
                run_id=run_id,
                state="DRAFT",
                created_at=now_utc,
            )
            self.drafts[existing.proposal_id] = existing
        self.jobs[job.job_id] = replace(
            job,
            status=c.JOB_STATUS_COMPLETED,
            proposal_id=existing.proposal_id,
            result_code="DRAFT_CREATED",
            lease_until=None,
        )
        return existing.proposal_id

    def request_input(self, lease: JobLease, requests: Sequence[InputRequest]) -> None:
        job = self._fence(lease, running=True)
        self.input_requests[job.job_id] = tuple(requests)
        self.jobs[job.job_id] = replace(
            job,
            status=c.JOB_STATUS_WAITING_INPUT,
            result_code="INPUT_REQUESTED",
            lease_until=None,
        )

    def close_case(self, lease: JobLease, reason_code: str) -> None:
        self.finish_job(lease, c.JOB_STATUS_CLOSED, reason_code)

    def finish_job(self, lease: JobLease, status: str, result_code: str) -> None:
        job = self._fence(lease, running=True)
        self.jobs[job.job_id] = replace(
            job, status=status, result_code=result_code, lease_until=None
        )
