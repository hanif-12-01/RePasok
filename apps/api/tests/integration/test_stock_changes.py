"""Stok baru: pertanyaan data terjawab, tugas diantrekan ulang, usulan menjadi STALE.

Baris yang biasanya ditulis pekerja (pertanyaan, simulasi, usulan, hold) dibuat langsung di sini.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import AgentJob, Hold, InputRequest, Proposal, SimulationRun
from app.services.common import utc_now

pytestmark = pytest.mark.integration


def _stock(sku: str = "SKU-DEMO-01", daily_demand: int = 5) -> dict:
    return {
        "sku": sku,
        "available": 30,
        "capacity": 40,
        "daily_demand": daily_demand,
        "unit": "unit",
        "measured_at": (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),
    }


def _jobs(engine) -> list[AgentJob]:
    with Session(engine) as db:
        return list(db.scalars(select(AgentJob).order_by(AgentJob.created_at)))


def _wait_for_input(engine, job_id: str, *store_ids: str) -> None:
    with Session(engine) as db, db.begin():
        db.get(AgentJob, job_id).status = "WAITING_INPUT"
        for store_id in store_ids:
            db.add(
                InputRequest(
                    id=f"ask-{store_id}",
                    job_id=job_id,
                    store_id=store_id,
                    field="candidate_stock",
                    reason_code="STOCK_DATA_STALE",
                    created_at=utc_now(),
                )
            )


def _answered(engine) -> dict[str, bool]:
    with Session(engine) as db:
        return {r.store_id: r.answered_at is not None for r in db.scalars(select(InputRequest))}


@pytest.mark.parametrize("answering", ["toko_a", "toko_b"])
def test_new_stock_answers_request_and_queues_new_job(world, login, answering):
    """toko_a = stok pesanan jangkar (versi berubah); toko_b = stok kandidat (versi sama)."""
    distributor, toko = login("distributor"), login(answering)
    store_id = answering.replace("toko_", "store-")
    body = {"order_id": "PO-A", "goal": "Cari jadwal aman"}
    old_id = distributor.post("/analyses", body).json()["job_id"]
    _wait_for_input(world, old_id, store_id)

    first = toko.post("/stocks", _stock(), key="jawab")
    assert first.status_code == 201, first.text

    old, new = _jobs(world)
    assert (old.id, old.status, old.result_code) == (old_id, "CLOSED", "SUPERSEDED_BY_NEW_DATA")
    assert (new.order_id, new.goal, new.status) == ("PO-A", "Cari jadwal aman", "QUEUED")
    assert (new.input_version != old.input_version) == (answering == "toko_a")
    assert _answered(world) == {store_id: True}
    closed = distributor.get(f"/analyses/{old_id}").json()
    assert (closed["pending_inputs"], closed["replacement_job_id"]) == ([], new.id)
    # Permintaan analisis identik mengembalikan tugas baru itu.
    assert distributor.post("/analyses", body).json()["job_id"] == new.id

    replay = login(answering)  # sesi lain, kunci sama
    assert replay.post("/stocks", {**_stock(), "measured_at": first.json()["measured_at"]}, key="jawab").json() == first.json()
    assert len(_jobs(world)) == 2


def test_unrelated_stock_leaves_request_open(world, login):
    distributor, toko_b, toko_c = login("distributor"), login("toko_b"), login("toko_c")
    job_id = distributor.post("/analyses", {"order_id": "PO-A", "goal": "g"}).json()["job_id"]
    _wait_for_input(world, job_id, "store-b")

    assert toko_c.post("/stocks", _stock()).status_code == 201  # toko lain
    assert toko_b.post("/stocks", _stock(sku="SKU-LAIN")).status_code == 201  # SKU lain
    assert _answered(world) == {"store-b": False}
    assert [(j.id, j.status) for j in _jobs(world)] == [(job_id, "WAITING_INPUT")]
    assert distributor.get(f"/analyses/{job_id}").json()["pending_inputs"] == [
        {"store_id": "store-b", "reason_code": "STOCK_DATA_STALE"}
    ]


@pytest.mark.parametrize("status", ["QUEUED", "RUNNING", "WAITING_INPUT"])
@pytest.mark.parametrize("change", ["order", "stock"])
def test_anchor_data_change_replaces_active_job(world, login, status, change):
    """Draf Teknis hlm. 11: jika data berubah, buat tugas baru (walau belum ada draf)."""
    distributor, toko_a = login("distributor"), login("toko_a")
    old_id = distributor.post("/analyses", {"order_id": "PO-A", "goal": "g"}).json()["job_id"]
    with Session(world) as db, db.begin():
        db.get(AgentJob, old_id).status = status

    if change == "order":
        response = distributor.patch("/orders/PO-A", {"label_status": "PAID", "expected_revision": 1})
        assert response.status_code == 200, response.text
    else:
        response = toko_a.post("/stocks", _stock(daily_demand=3))
        assert response.status_code == 201, response.text

    old, new = _jobs(world)
    assert (old.id, old.status, old.result_code) == (old_id, "CLOSED", "SUPERSEDED_BY_NEW_DATA")
    assert (new.order_id, new.goal, new.status) == ("PO-A", "g", "QUEUED")
    assert new.input_version != old.input_version


def test_other_order_or_store_change_keeps_active_job(world, login):
    """Data kandidat ditangani pekerja lewat pemeriksaan ulang, bukan dengan mengganti tugas."""
    distributor, toko_b = login("distributor"), login("toko_b")
    job_id = distributor.post("/analyses", {"order_id": "PO-A", "goal": "g"}).json()["job_id"]

    assert distributor.patch("/orders/PO-B", {"label_status": "PAID", "expected_revision": 1}).status_code == 200
    assert toko_b.post("/stocks", _stock()).status_code == 201

    assert [(j.id, j.status) for j in _jobs(world)] == [(job_id, "QUEUED")]


def _add_proposal(db: Session, job_id: str, suffix: str, state: str, orders: tuple[str, str]) -> None:
    now = utc_now()
    db.add(
        SimulationRun(
            id=f"run-{suffix}",
            job_id=job_id,
            pair_ids={"order_ids": list(orders)},
            snapshot_ids={o: f"snap-{o[-1].lower()}-demo" for o in orders},
            slot_versions={o: 1 for o in orders},
            policy_version="v0.1-draft",
            input_version=f"v1:{suffix}",
            metrics={},
            swap_class="PASS",
            created_at=now,
        )
    )
    db.flush()
    db.add(Proposal(id=f"prop-{suffix}", run_id=f"run-{suffix}", state=state, revision=1, created_by="user-distributor", created_at=now))
    db.flush()


@pytest.mark.parametrize("state", ["DRAFT", "PENDING", "READY"])
def test_new_stock_marks_open_proposals_stale_and_releases_holds(world, login, state):
    distributor, toko_b = login("distributor"), login("toko_b")
    job_id = distributor.post("/analyses", {"order_id": "PO-A", "goal": "g"}).json()["job_id"]
    with Session(world) as db, db.begin():
        db.get(AgentJob, job_id).status = "COMPLETED"
        _add_proposal(db, job_id, "ab", state, ("PO-A", "PO-B"))
        _add_proposal(db, job_id, "ac", "DRAFT", ("PO-A", "PO-C"))
        _add_proposal(db, job_id, "lama", "REJECTED", ("PO-A", "PO-B"))
        for order_id in ("PO-A", "PO-B"):
            db.add(Hold(id=f"hold-{order_id}", order_id=order_id, proposal_id="prop-ab", active=True, created_at=utc_now()))

    assert toko_b.post("/stocks", _stock()).status_code == 201

    with Session(world) as db:
        states = {p.id: p.state for p in db.scalars(select(Proposal))}
        holds = db.scalars(select(Hold)).all()
    assert states == {"prop-ab": "STALE", "prop-ac": "DRAFT", "prop-lama": "REJECTED"}
    assert len(holds) == 2 and all(not h.active and h.released_at for h in holds)
    assert [(j.order_id, j.status) for j in _jobs(world)] == [("PO-A", "COMPLETED"), ("PO-A", "QUEUED")]


@pytest.mark.parametrize(
    "actor,body",
    [("toko_b", {"opt_in": False}), ("distributor", {"label_status": "LABELED"})],
)
def test_order_change_marks_proposals_of_that_order_stale(world, login, actor, body):
    distributor = login("distributor")
    user = distributor if actor == "distributor" else login(actor)
    job_id = distributor.post("/analyses", {"order_id": "PO-A", "goal": "g"}).json()["job_id"]
    with Session(world) as db, db.begin():
        db.get(AgentJob, job_id).status = "COMPLETED"
        _add_proposal(db, job_id, "ab", "PENDING", ("PO-A", "PO-B"))
        _add_proposal(db, job_id, "ac", "DRAFT", ("PO-A", "PO-C"))
        db.add(Hold(id="hold-b", order_id="PO-B", proposal_id="prop-ab", active=True, created_at=utc_now()))

    response = user.patch("/orders/PO-B", {**body, "expected_revision": 1})
    assert response.status_code == 200, response.text

    with Session(world) as db:
        assert {p.id: p.state for p in db.scalars(select(Proposal))} == {"prop-ab": "STALE", "prop-ac": "DRAFT"}
        assert db.get(Hold, "hold-b").active is False
    assert [j.status for j in _jobs(world)] == ["COMPLETED", "QUEUED"]
