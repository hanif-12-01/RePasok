"""`SqlAgentStore` pada PostgreSQL nyata, dengan MODEL TIRUAN (MOCK).

Penyimpanan berjalan sebagai role `repasok_worker` hasil migrasi 0002 (`SET ROLE`),
jadi hak least-privilege yang sebenarnya ikut teruji. Penolakan hak diperiksa di
`test_worker_role.py`. Tidak ada panggilan Gemini nyata.
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.agent.executor import ToolExecutor
from app.agent.ports import InputRequest as AskFor
from app.agent.ports import JobLease, LeaseLost
from app.agent.sql_store import SqlAgentStore
from app.agent.worker import build_store, run_job, run_worker_once
from app.config import get_settings
from app.db import _engine_for
from app.models.entities import (
    AgentEvent,
    AgentJob,
    Hold,
    InputRequest,
    Order,
    Proposal,
    SimulationRun,
    Slot,
    StockHead,
)
from app.seed_demo import DEMO_STORES
from app.services.analysis_jobs import enqueue_analysis
from tests.unit.test_agent_executor import (
    FIND,
    RANK,
    READ,
    SIM_AB,
    PolicyMockModel,
    ScriptedMockModel,
)

pytestmark = pytest.mark.integration

ROLE = "repasok_worker"
GOAL = "FIND_SAFE_SWAP"


@pytest.fixture(scope="module")
def worker_url(engine, database_url) -> str:
    # lock_timeout: bila sebuah tes macet pada kunci, gagal alih-alih menggantung.
    url = make_url(database_url).update_query_dict(
        {"options": f"-c role={ROLE} -c lock_timeout=10000"}
    )
    return url.render_as_string(hide_password=False)


@pytest.fixture(scope="module")
def worker_engine(worker_url):
    restricted = create_engine(worker_url)
    yield restricted
    restricted.dispose()


@pytest.fixture
def store(world, worker_engine) -> SqlAgentStore:
    settings = get_settings()
    return SqlAgentStore(
        worker_engine,
        timezone_name=settings.default_timezone,
        policy_version=settings.policy_version,
    )


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _enqueue(engine, order_id: str = "PO-A", goal: str = GOAL) -> str:
    """Lewat fungsi API yang sama dengan `POST /analyses`."""
    with Session(engine) as db, db.begin():
        order = db.get(Order, order_id)
        return enqueue_analysis(db, order, db.get(Slot, order.slot_id), goal, "trace-uji").id


def _job(engine, job_id: str) -> AgentJob:
    with Session(engine) as db:
        return db.get(AgentJob, job_id)


def _all(engine, model, **filters):
    with Session(engine) as db:
        return list(db.scalars(select(model).filter_by(**filters)))


def _work(store, model=None):
    return run_worker_once(
        store, model or PolicyMockModel(), policy_version=store.policy_version
    )


def _partners(engine, proposal_id: str) -> list[str]:
    with Session(engine) as db:
        run = db.get(SimulationRun, db.get(Proposal, proposal_id).run_id)
        return run.pair_ids["order_ids"]


def _executor(store, job, now=_now) -> ToolExecutor:
    return ToolExecutor(
        store, job, policy_version=store.policy_version, model_mode="MOCK", now=now
    )


def _ranked_executor(store) -> ToolExecutor:
    executor = _executor(store, store.claim_job(_now(), 90, 1))
    assert "error" not in executor.execute(*READ)
    for ref in executor.execute(*FIND)["candidates"]:
        assert "error" not in executor.execute("simulate_pair", {"candidate_ref": ref})
    assert "error" not in executor.execute(*RANK)
    return executor


def _stock_body(daily_demand: int = 2, available: int = 30, capacity: int = 40) -> dict:
    return {
        "sku": "SKU-DEMO-01",
        "available": available,
        "capacity": capacity,
        "daily_demand": daily_demand,
        "unit": "unit",
        "measured_at": (_now() - timedelta(seconds=5)).isoformat(),
    }


def _wait_until_blocked(engine, timeout: float = 8.0) -> None:
    """Tunggu sampai ada koneksi yang benar-benar menunggu kunci."""
    deadline = time.monotonic() + timeout
    query = text(
        "SELECT count(*) FROM pg_stat_activity "
        "WHERE datname = current_database() AND wait_event_type = 'Lock'"
    )
    while time.monotonic() < deadline:
        with engine.connect() as connection:
            if connection.scalar(query):
                return
        time.sleep(0.05)
    raise AssertionError("Tidak ada koneksi yang menunggu kunci.")


class _Thread(threading.Thread):
    def __init__(self, action) -> None:
        super().__init__(daemon=True)
        self.action, self.result, self.error = action, None, None

    def run(self) -> None:
        try:
            self.result = self.action()
        except BaseException as exc:  # diteruskan ke tes
            self.error = exc


class HookedMockModel(PolicyMockModel):
    """MOCK: menjalankan `hook` tepat sebelum model meminta alat `before`."""

    def __init__(self, before: str, hook) -> None:
        super().__init__()
        self.before, self.hook = before, hook

    def next_calls(self, allowed_tools, timeout_seconds):
        calls = super().next_calls(allowed_tools, timeout_seconds)
        if calls[0].name == self.before and self.hook:
            self.hook, hook = None, self.hook
            hook()
        return calls


# --- pemasangan ----------------------------------------------------------------


def test_build_store_uses_worker_url(world, worker_url, monkeypatch):
    monkeypatch.setenv("WORKER_DATABASE_URL", worker_url)
    get_settings.cache_clear()
    built = build_store()
    try:
        assert isinstance(built, SqlAgentStore)
        with _engine_for(worker_url).connect() as connection:
            assert connection.scalar(text("SELECT current_user")) == ROLE
        job_id = _enqueue(world)
        assert built.claim_job(_now(), 90, 1).job_id == job_id
    finally:
        _engine_for(worker_url).dispose()


# --- alur penuh ---------------------------------------------------------------


def test_demo_story_through_api_and_worker(store, world, login):
    distributor, toko_b = login("distributor"), login("toko_b")
    before = {o.id: o.slot_id for o in _all(world, Order)}
    created = distributor.post("/analyses", {"order_id": "PO-A", "goal": GOAL})
    assert created.status_code == 202, created.text
    job_id = created.json()["job_id"]

    first = _work(store)
    assert (first.status, first.result_code) == ("COMPLETED", "DRAFT_CREATED")
    assert _partners(world, first.proposal_id) == ["PO-A", "PO-B"]
    status = distributor.get(f"/analyses/{job_id}").json()
    assert status["status"] == "COMPLETED" and status["proposal_id"] == first.proposal_id
    assert [t["tool"] for t in status["tools"]] == [
        "read_case",
        "find_candidates",
        *["simulate_pair"] * 5,
        "rank_candidates",
        "create_draft",
    ]
    runs = _all(world, SimulationRun, job_id=job_id)
    assert {r.pair_ids["order_ids"][1]: r.swap_class for r in runs} == {
        "PO-B": "PASS",
        "PO-C": "PASS",
        "PO-D": "PASS",
        "PO-E": "FRAGILE",
        "PO-F": "FAIL",
    }
    assert len(runs[0].metrics["proposed"]) == 4 and runs[0].metrics["base_date"]
    assert set(runs[0].snapshot_ids) == set(runs[0].pair_ids["order_ids"])
    events = _all(world, AgentEvent, job_id=job_id)
    assert {e.payload_redacted["model_mode"] for e in events} == {"MOCK"}
    (draft,) = _all(world, Proposal)
    assert (draft.state, draft.created_by, draft.published_at) == ("DRAFT", "agent-worker", None)
    assert _all(world, Hold) == []

    # B mengonfirmasi 5 unit/hari lewat API: draf lama STALE, tugas baru diantrekan.
    posted = toko_b.post("/stocks", _stock_body(daily_demand=5))
    assert posted.status_code == 201, posted.text
    second = _work(store)
    assert second.status == "COMPLETED"
    assert _partners(world, second.proposal_id) == ["PO-A", "PO-C"]
    states = {p.id: p.state for p in _all(world, Proposal)}
    assert states == {first.proposal_id: "STALE", second.proposal_id: "DRAFT"}
    new_job_id = next(j.id for j in _all(world, AgentJob) if j.proposal_id == second.proposal_id)
    classes = {
        r.pair_ids["order_ids"][1]: r.swap_class
        for r in _all(world, SimulationRun, job_id=new_job_id)
    }
    assert classes == {
        "PO-B": "FRAGILE",
        "PO-C": "PASS",
        "PO-D": "PASS",
        "PO-E": "FRAGILE",
        "PO-F": "FAIL",
    }
    assert {o.id: o.slot_id for o in _all(world, Order)} == before
    assert _work(store) is None

    # Tugas lama tetap COMPLETED, tetapi API memberi tahu bahwa drafnya sudah basi.
    old = distributor.get(f"/analyses/{job_id}").json()
    new = distributor.get(f"/analyses/{new_job_id}").json()
    assert (old["order_id"], old["proposal_state"]) == ("PO-A", "STALE")
    assert (new["order_id"], new["proposal_state"]) == ("PO-A", "DRAFT")


def test_anchor_change_during_run_hands_over_to_replacement_job(store, world, login):
    toko_a = login("toko_a")
    job_id = _enqueue(world)

    def change():
        response = toko_a.post("/stocks", _stock_body(4, available=12, capacity=30))
        assert response.status_code == 201, response.text

    outcome = _work(store, HookedMockModel("rank_candidates", change))
    assert (outcome.status, outcome.result_code) == ("CLOSED", "LEASE_LOST")
    assert _job(world, job_id).result_code == "SUPERSEDED_BY_NEW_DATA"
    assert _all(world, Proposal) == []
    assert _work(store).status == "COMPLETED"


def test_missing_stock_waits_then_resumes_after_api_answer(store, world, login):
    with world.begin() as connection:
        # Keadaan "toko belum pernah mengisi stok": tanpa head maupun snapshot.
        connection.execute(text("DELETE FROM stock_heads WHERE store_id = 'store-a'"))
        connection.execute(text("DELETE FROM stock_snapshots WHERE store_id = 'store-a'"))
    job_id = _enqueue(world)
    outcome = _work(store)
    assert outcome.status == "WAITING_INPUT"
    job = _job(world, job_id)
    assert (job.status, job.lease_until) == ("WAITING_INPUT", None)
    (ask,) = _all(world, InputRequest)
    assert (ask.store_id, ask.field, ask.reason_code) == ("store-a", "stock", "STOCK_MISSING")
    assert _work(store) is None

    posted = login("toko_a").post("/stocks", _stock_body(4, available=12, capacity=30))
    assert posted.status_code == 201, posted.text
    assert _work(store).status == "COMPLETED"
    assert _job(world, job_id).status == "CLOSED"


@pytest.mark.parametrize("store_id", ["store-a", "store-b"])
def test_stock_with_other_unit_is_rejected(store, world, store_id):
    with world.begin() as connection:
        connection.execute(
            text("UPDATE stock_snapshots SET unit = 'dus' WHERE store_id = :s"), {"s": store_id}
        )
    job_id = _enqueue(world)
    outcome = _work(store)
    if store_id == "store-a":
        assert outcome.status == "WAITING_INPUT"
        (ask,) = _all(world, InputRequest)
        assert (ask.store_id, ask.reason_code) == ("store-a", "STOCK_UNIT_MISMATCH")
    else:
        assert _partners(world, outcome.proposal_id) == ["PO-A", "PO-C"]
        find = next(
            e
            for e in _all(world, AgentEvent, job_id=job_id)
            if e.tool == "find_candidates"
        )
        assert find.payload_redacted["excluded_reasons"] == {"STOCK_UNIT_MISMATCH": 1}


def test_rejected_pair_is_not_offered_again(store, world):
    _enqueue(world)
    first = _work(store)
    with world.begin() as connection:
        connection.execute(text("UPDATE proposals SET state = 'REJECTED'"))
    _enqueue(world)
    second = _work(store)
    assert _partners(world, second.proposal_id) == ["PO-A", "PO-C"]
    assert second.proposal_id != first.proposal_id


def test_same_pair_version_reuses_the_draft(store, world):
    _enqueue(world)
    first = _work(store)
    _enqueue(world, goal="TUJUAN_LAIN")
    second = _work(store)
    assert first.proposal_id == second.proposal_id
    assert len(_all(world, Proposal)) == 1


# --- klaim, sewa, pembatalan ---------------------------------------------------


def test_two_concurrent_claimers_get_one_job_once(store, world):
    for attempt in range(5):
        job_id = _enqueue(world, goal=f"UJI_{attempt}")
        barrier = threading.Barrier(2)

        def claim():
            barrier.wait()
            return store.claim_job(_now(), 90, 1)

        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: claim(), range(2)))
        claimed = [r for r in results if r is not None]
        assert [r.job_id for r in claimed] == [job_id]
        assert _job(world, job_id).attempts == 1


def test_claim_skips_a_locked_row_without_waiting(store, world):
    oldest = _enqueue(world, "PO-A")
    other = _enqueue(world, "PO-B")
    with world.connect() as holder, holder.begin():
        holder.execute(
            text("SELECT id FROM agent_jobs WHERE id = :i FOR UPDATE"), {"i": oldest}
        )
        started = time.monotonic()
        assert store.claim_job(_now(), 90, 1).job_id == other
        assert time.monotonic() - started < 5


def test_lease_recovery_once_with_fencing(store, world):
    job_id = _enqueue(world)
    old = _executor(store, store.claim_job(_now(), 90, 1))
    old.execute(*READ)
    assert store.claim_job(_now(), 90, 1) is None  # sewa masih berlaku

    later = lambda: _now() + timedelta(seconds=91)  # noqa: E731
    recovered = store.claim_job(later(), 90, 1)
    assert (recovered.job_id, recovered.attempts) == (job_id, 2)
    with pytest.raises(LeaseLost):
        old.execute(*FIND)
    stale_lease = JobLease(job_id, 1)
    with pytest.raises(LeaseLost):
        store.finish_job(stale_lease, "FAILED", "PEKERJA_LAMA")
    with pytest.raises(LeaseLost):
        store.close_case(stale_lease, "NO_SAFE_CANDIDATE")

    outcome = run_job(
        store, PolicyMockModel(), recovered, policy_version=store.policy_version, now=later
    )
    assert outcome.status == "COMPLETED"
    events = sorted(_all(world, AgentEvent, job_id=job_id), key=lambda e: e.seq)
    assert [e.seq for e in events] == list(range(1, len(events) + 1))
    # read_case percobaan pertama ikut terhitung: 1 + 9 panggilan (lima simulasi).
    assert len([e for e in events if e.tool not in ("worker", "model_call")]) == 10


def test_recovery_is_exhausted_after_one_retry(store, world):
    job_id = _enqueue(world)
    start = _now()
    assert store.claim_job(start, 90, 1).attempts == 1
    assert store.claim_job(start + timedelta(seconds=91), 90, 1).attempts == 2
    assert store.claim_job(start + timedelta(seconds=182), 90, 1) is None
    job = _job(world, job_id)
    assert (job.status, job.result_code, job.lease_until) == ("FAILED", "RECOVERY_EXHAUSTED", None)


@pytest.mark.parametrize("before", ["find_candidates", "rank_candidates", "create_draft"])
def test_cancel_during_run_leaves_job_cancelled(store, world, login, before):
    distributor = login("distributor")
    job_id = _enqueue(world)

    def cancel():
        response = distributor.post(f"/analyses/{job_id}/cancel")
        assert response.status_code == 200, response.text

    outcome = _work(store, HookedMockModel(before, cancel))
    assert (outcome.status, outcome.result_code) == ("CANCELLED", "LEASE_LOST")
    job = _job(world, job_id)
    assert (job.status, job.proposal_id, job.result_code) == ("CANCELLED", None, None)
    assert _all(world, Proposal) == []


@pytest.mark.parametrize("operation", ["finish_job", "request_input", "close_case"])
def test_cancel_in_flight_is_never_overwritten(store, world, operation):
    """Pembatalan memegang kunci baris saat worker mencoba menulis status."""
    job_id = _enqueue(world)
    lease = JobLease(job_id, store.claim_job(_now(), 90, 1).attempts)
    actions = {
        "finish_job": lambda: store.finish_job(lease, "FAILED", "X"),
        "request_input": lambda: store.request_input(
            lease, [AskFor("PO-A", "store-a", "stock", "STOCK_MISSING")]
        ),
        "close_case": lambda: store.close_case(lease, "NO_SAFE_CANDIDATE"),
    }
    with world.connect() as canceller:
        transaction = canceller.begin()
        canceller.execute(
            text("UPDATE agent_jobs SET status = 'CANCELLED' WHERE id = :i"), {"i": job_id}
        )
        worker = _Thread(actions[operation])
        worker.start()
        _wait_until_blocked(world)
        transaction.commit()
    worker.join(10)
    assert isinstance(worker.error, LeaseLost), worker.error
    assert _job(world, job_id).status == "CANCELLED"
    assert _all(world, InputRequest) == []


def test_cancel_in_flight_blocks_the_draft(store, world):
    job_id = _enqueue(world)
    executor = _ranked_executor(store)
    with world.connect() as canceller:
        transaction = canceller.begin()
        canceller.execute(
            text("UPDATE agent_jobs SET status = 'CANCELLED' WHERE id = :i"), {"i": job_id}
        )
        worker = _Thread(lambda: executor.execute("create_draft", {"run_ref": "sim_1"}))
        worker.start()
        _wait_until_blocked(world)
        transaction.commit()
    worker.join(10)
    assert isinstance(worker.error, LeaseLost), worker.error
    assert _job(world, job_id).status == "CANCELLED"
    assert _all(world, Proposal) == []


def test_stock_change_committing_during_draft_write_is_detected(store, world):
    """Pemeriksaan awal lolos; perubahan stok di-commit saat transaksi draf menunggu kunci."""
    job_id = _enqueue(world)
    executor = _ranked_executor(store)
    with world.connect() as writer:
        transaction = writer.begin()
        writer.execute(
            text("SELECT id FROM stock_heads WHERE store_id = 'store-b' FOR UPDATE")
        )
        writer.execute(
            text(
                "INSERT INTO stock_snapshots (id, store_id, sku, available, capacity, "
                "daily_demand, unit, measured_at, revision, created_at) "
                "VALUES ('snap-b-2', 'store-b', 'SKU-DEMO-01', 30, 40, 5, 'unit', now(), 2, now())"
            )
        )
        writer.execute(
            text(
                "UPDATE stock_heads SET current_snapshot_id = 'snap-b-2', revision = 2 "
                "WHERE store_id = 'store-b'"
            )
        )
        worker = _Thread(lambda: executor.execute("create_draft", {"run_ref": "sim_1"}))
        worker.start()
        _wait_until_blocked(world)
        transaction.commit()
    worker.join(10)
    assert worker.error is None, worker.error
    assert worker.result["error"] == "STALE_VERSION"
    assert _all(world, Proposal) == []
    assert _job(world, job_id).status == "RUNNING"
    assert executor.execute(*SIM_AB)["swap_class"] == "FRAGILE"
    assert len(_all(world, StockHead)) == len(DEMO_STORES)


def test_event_and_run_writes_are_fenced(store, world):
    job_id = _enqueue(world)
    model = ScriptedMockModel(READ, FIND, SIM_AB)
    model.on_turn = lambda turn: turn == 2 and _cancel(world, job_id)
    outcome = _work(store, model)
    assert outcome.result_code == "LEASE_LOST"
    assert _all(world, SimulationRun) == []


def _cancel(engine, job_id: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE agent_jobs SET status = 'CANCELLED' WHERE id = :i"), {"i": job_id}
        )
