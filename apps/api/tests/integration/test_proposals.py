"""Persetujuan tiga pihak pada PostgreSQL nyata. Draf dibuat pekerja dengan MODEL TIRUAN (MOCK)."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.entities import (
    AgentJob,
    AuditEvent,
    Decision,
    Hold,
    Order,
    Proposal,
    SimulationRun,
    Slot,
)
from app.seed_demo import DEMO_STORES
from app.services.common import utc_now
from tests.integration.test_agent_sql_store import (  # noqa: F401 - fixture pekerja
    _enqueue,
    _work,
    store,
    worker_engine,
    worker_url,
)

pytestmark = pytest.mark.integration

ORIGINAL_SLOTS = {f"PO-{s.key.upper()}": f"slot-{s.key}-demo" for s in DEMO_STORES}
SWAPPED_AB = {**ORIGINAL_SLOTS, "PO-A": "slot-b-demo", "PO-B": "slot-a-demo"}


@pytest.fixture
def draft(world, store) -> str:  # noqa: F811
    job_id = _enqueue(world)
    _work(store)
    with Session(world) as db:
        proposal_id = db.get(AgentJob, job_id).proposal_id
    assert proposal_id
    return proposal_id


@pytest.fixture
def people(login):
    return {name: login(name) for name in ("distributor", "toko_a", "toko_b", "toko_c")}


def _publish(people, proposal_id, key=None):
    return people["distributor"].post(f"/proposals/{proposal_id}/publish", {"revision": 1}, key=key)


def _decide(people, who, proposal_id, choice="APPROVE", key=None):
    return people[who].post(
        f"/proposals/{proposal_id}/decisions", {"revision": 1, "choice": choice}, key=key
    )


def _commit(people, proposal_id, key=None):
    return people["distributor"].post(f"/proposals/{proposal_id}/commit", {"revision": 1}, key=key)


def _ready(people, proposal_id):
    assert _publish(people, proposal_id).status_code == 200
    assert _decide(people, "toko_a", proposal_id).json()["state"] == "PENDING"
    assert _decide(people, "toko_b", proposal_id).json()["state"] == "READY"


def _slots(engine) -> dict[str, str]:
    with Session(engine) as db:
        return {o.id: o.slot_id for o in db.scalars(select(Order))}


def _state(engine, proposal_id) -> str:
    with Session(engine) as db:
        return db.get(Proposal, proposal_id).state


def _active_holds(engine) -> set[str]:
    with Session(engine) as db:
        return set(db.scalars(select(Hold.order_id).where(Hold.active.is_(True))))


def _count(engine, action) -> int:
    with Session(engine) as db:
        return len(list(db.scalars(select(AuditEvent).where(AuditEvent.action == action))))


def _expire(engine, proposal_id):
    with Session(engine) as db, db.begin():
        db.get(Proposal, proposal_id).expires_at = utc_now() - timedelta(seconds=1)


def _assert_code(response, status, code):
    assert (response.status_code, response.json().get("code")) == (status, code), response.text


def test_publish_holds_both_orders_and_replays(world, people, draft):
    first = _publish(people, draft, key="terbit")
    assert first.status_code == 200, first.text
    body = first.json()
    assert (body["state"], body["revision"]) == ("PENDING", 1)
    assert body["expires_at"]
    assert _active_holds(world) == {"PO-A", "PO-B"}
    assert _publish(people, draft, key="terbit").json() == body
    _assert_code(_publish(people, draft), 409, "PROPOSAL_NOT_DRAFT")
    assert _count(world, "PROPOSAL_PUBLISHED") == 1
    assert _slots(world) == ORIGINAL_SLOTS


def test_three_party_approval_then_atomic_swap(world, people, draft):
    _ready(people, draft)
    assert _slots(world) == ORIGINAL_SLOTS  # dua persetujuan toko belum mengubah jadwal

    done = _commit(people, draft, key="sah")
    assert done.status_code == 200, done.text
    assert done.json()["state"] == "COMMITTED"
    assert {a["order_id"]: a["slot_id"] for a in done.json()["assignments"]} == {
        "PO-A": "slot-b-demo",
        "PO-B": "slot-a-demo",
    }
    assert _slots(world) == SWAPPED_AB
    assert _active_holds(world) == set()
    with Session(world) as db:
        assert [db.get(Order, o).revision for o in ("PO-A", "PO-B", "PO-C")] == [2, 2, 1]
        parties = set(db.scalars(select(Decision.party_id).where(Decision.proposal_id == draft)))
    assert parties == {"store-a", "store-b", "dist-demo"}
    assert _commit(people, draft, key="sah").json() == done.json()
    _assert_code(_commit(people, draft), 409, "PROPOSAL_ALREADY_COMMITTED")
    assert _count(world, "PROPOSAL_COMMITTED") == 1
    # Tanggal pada tampilan tetap seperti yang disetujui, walau slot sudah ditukar.
    impact = people["toko_a"].get(f"/proposals/{draft}").json()["my_impact"]
    assert impact["proposed_eta_date"] < impact["current_eta_date"]


def test_each_role_sees_only_its_part(world, people, draft, login):
    path = f"/proposals/{draft}"
    _assert_code(people["toko_a"].get(path), 404, "NOT_FOUND")  # draf belum terlihat
    _assert_code(login("distributor_lain").get(path), 404, "NOT_FOUND")
    assert people["distributor"].get(path).status_code == 200
    assert _publish(people, draft).status_code == 200

    _assert_code(people["toko_c"].get(path), 404, "NOT_FOUND")
    _assert_code(_decide(people, "toko_c", draft), 404, "NOT_FOUND")

    store_view = people["toko_a"].get(path).json()["my_impact"]
    assert store_view["order_id"] == "PO-A"
    today = date.fromisoformat(store_view["current_eta_date"]) - timedelta(days=5)
    assert date.fromisoformat(store_view["proposed_eta_date"]) == today + timedelta(days=1)
    assert [s["late_days"] for s in store_view["projection"]["proposed"]] == [0, 1]
    assert all(s["safe"] for s in store_view["projection"]["proposed"])
    assert "PO-B" not in str(store_view) and "store-b" not in str(store_view)

    distributor_view = people["distributor"].get(path).json()["my_impact"]
    assert [o["order_id"] for o in distributor_view["orders"]] == ["PO-A", "PO-B"]
    for secret in ("projection", "total_shortage", "ending_stock"):
        assert secret not in str(distributor_view)


def test_role_csrf_and_revision_are_enforced(world, people, draft):
    _assert_code(
        people["toko_a"].post(f"/proposals/{draft}/publish", {"revision": 1}), 403, "FORBIDDEN"
    )
    _assert_code(
        people["distributor"].post(f"/proposals/{draft}/publish", {"revision": 2}),
        409,
        "VERSION_CONFLICT",
    )
    assert _publish(people, draft).status_code == 200
    _assert_code(_decide(people, "distributor", draft), 403, "FORBIDDEN")
    _assert_code(
        people["toko_a"].post(f"/proposals/{draft}/commit", {"revision": 1}), 403, "FORBIDDEN"
    )
    no_csrf = people["toko_a"].client.post(
        f"/api/v1/proposals/{draft}/decisions",
        json={"revision": 1, "choice": "APPROVE"},
        headers={"Idempotency-Key": "tanpa-csrf"},
    )
    _assert_code(no_csrf, 403, "CSRF_INVALID")
    _assert_code(_commit(people, draft), 409, "PROPOSAL_NOT_READY")
    assert _decide(people, "toko_a", draft).status_code == 200
    _assert_code(_decide(people, "toko_a", draft, "REJECT"), 409, "ALREADY_DECIDED")
    _assert_code(_commit(people, draft), 409, "PROPOSAL_NOT_READY")


def test_rejection_releases_holds_and_hides_who_rejected(world, people, draft):
    assert _publish(people, draft).status_code == 200
    assert _decide(people, "toko_b", draft, "REJECT").json()["state"] == "REJECTED"
    assert _active_holds(world) == set()
    assert _slots(world) == ORIGINAL_SLOTS
    _assert_code(_decide(people, "toko_a", draft), 409, "PROPOSAL_REJECTED")
    _assert_code(_commit(people, draft), 409, "PROPOSAL_REJECTED")

    seen_by_a = people["toko_a"].get(f"/proposals/{draft}/history").json()["events"]
    assert [e["action"] for e in seen_by_a] == ["PROPOSAL_PUBLISHED", "PROPOSAL_REJECTED"]
    assert "store-b" not in str(seen_by_a)
    seen_by_distributor = people["distributor"].get(f"/proposals/{draft}/history").json()["events"]
    assert [e["action"] for e in seen_by_distributor] == [
        "PROPOSAL_PUBLISHED",
        "STORE_DECISION",
        "PROPOSAL_REJECTED",
    ]


@pytest.mark.parametrize("step", ["decide", "commit"])
def test_expiry_is_persisted_even_though_the_request_fails(world, people, draft, step):
    if step == "decide":
        assert _publish(people, draft).status_code == 200
    else:
        _ready(people, draft)
    _expire(world, draft)

    attempt = (
        (lambda: _decide(people, "toko_a", draft, key="telat"))
        if step == "decide"
        else (lambda: _commit(people, draft, key="telat"))
    )
    _assert_code(attempt(), 410, "PROPOSAL_EXPIRED")
    assert _state(world, draft) == "EXPIRED"
    assert _active_holds(world) == set()
    assert _slots(world) == ORIGINAL_SLOTS
    _assert_code(attempt(), 410, "PROPOSAL_EXPIRED")  # ulangan bukan respons kosong 200
    assert _count(world, "PROPOSAL_EXPIRED") == 1


def test_read_marks_expired_and_worker_ignores_overdue_holds(world, people, draft, store):  # noqa: F811
    assert _publish(people, draft).status_code == 200
    now = datetime.now(timezone.utc)

    def on_hold() -> set[str]:
        return {b.order.order_id for b in store.load_case("PO-A", now).orders if b.on_hold}

    assert on_hold() == {"PO-A", "PO-B"}
    _expire(world, draft)
    assert on_hold() == set()  # status di tabel belum diperbarui
    assert people["toko_a"].get(f"/proposals/{draft}").json()["state"] == "EXPIRED"
    assert _active_holds(world) == set()


def test_stock_change_after_one_approval_makes_it_stale(world, people, draft, store):  # noqa: F811
    assert _publish(people, draft).status_code == 200
    assert _decide(people, "toko_a", draft).status_code == 200
    changed = people["toko_b"].post(
        "/stocks",
        {
            "sku": "SKU-DEMO-01",
            "available": 30,
            "capacity": 40,
            "daily_demand": 5,
            "unit": "unit",
            "measured_at": (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat(),
        },
    )
    assert changed.status_code == 201, changed.text
    assert _state(world, draft) == "STALE"
    assert _active_holds(world) == set()
    _assert_code(_decide(people, "toko_b", draft), 409, "PROPOSAL_STALE")
    _assert_code(_commit(people, draft), 409, "PROPOSAL_STALE")
    assert _slots(world) == ORIGINAL_SLOTS
    history = people["toko_b"].get(f"/proposals/{draft}/history").json()["events"]
    assert [e["action"] for e in history] == ["PROPOSAL_PUBLISHED", "PROPOSAL_STALE"]

    # Draf hlm. 10: pencarian diulang dari data terbaru dan berpindah ke pasangan A-C.
    _work(store)
    with Session(world) as db:
        new = db.scalars(select(Proposal).where(Proposal.state == "DRAFT")).one()
        assert db.get(SimulationRun, new.run_id).pair_ids["order_ids"] == ["PO-A", "PO-C"]
        assert db.scalars(select(Decision).where(Decision.proposal_id == new.id)).all() == []


@pytest.mark.parametrize("step", ["publish", "commit"])
def test_revalidation_catches_change_nobody_pushed(world, people, draft, step):
    """Kiriman kedua untuk toko+SKU yang sama tidak menandai STALE; pemeriksaan ulang harus."""
    if step == "commit":
        _ready(people, draft)
    with Session(world) as db, db.begin():
        base = db.get(Slot, "slot-b-demo")
        db.add(
            Slot(
                id="slot-b2",
                distributor_id=base.distributor_id,
                route_id=base.route_id,
                service=base.service,
                eta_date=base.eta_date + timedelta(days=2),
                cutoff_at=base.cutoff_at,
                cost_idr=base.cost_idr,
                revision=1,
            )
        )
        db.flush()
        order = db.get(Order, "PO-B")
        db.add(
            Order(
                id="PO-B2",
                store_id=order.store_id,
                sku=order.sku,
                qty=order.qty,
                unit=order.unit,
                slot_id="slot-b2",
                status="ALLOCATED",
                revision=1,
                opt_in=True,
                earliest=order.earliest,
                latest=order.latest,
            )
        )

    attempt = _publish if step == "publish" else _commit
    _assert_code(attempt(people, draft, key="basi"), 409, "PROPOSAL_STALE")
    assert _state(world, draft) == "STALE"
    assert _active_holds(world) == set()
    assert _slots(world)["PO-A"] == "slot-a-demo"
    _assert_code(attempt(people, draft, key="basi"), 409, "PROPOSAL_STALE")
    with Session(world) as db:
        reasons = db.scalars(
            select(AuditEvent.after).where(AuditEvent.action == "PROPOSAL_STALE")
        ).all()
        queued = db.scalars(select(AgentJob).where(AgentJob.status == "QUEUED")).all()
    assert [r["reason_code"] for r in reasons] == ["MULTIPLE_DELIVERIES_FOR_STORE_SKU"]
    assert [j.order_id for j in queued] == ["PO-A"]


def test_cannot_publish_while_an_order_is_held(world, people, draft):
    with Session(world) as db, db.begin():
        run = db.get(SimulationRun, db.get(Proposal, draft).run_id)
        db.add(
            Proposal(
                id="prop-lain",
                run_id=run.id,
                state="PENDING",
                revision=1,
                created_by="uji",
                created_at=utc_now(),
                published_at=utc_now(),
                expires_at=utc_now() + timedelta(minutes=10),
            )
        )
        db.flush()
        db.add(Hold(id="hold-lain", order_id="PO-B", proposal_id="prop-lain", active=True, created_at=utc_now()))

    _assert_code(_publish(people, draft), 409, "ORDER_ON_HOLD")
    assert _state(world, draft) == "DRAFT"
    _expire(world, "prop-lain")
    assert _publish(people, draft).status_code == 200  # penahanan lewat waktu dilepas
    assert _state(world, "prop-lain") == "EXPIRED"


def test_simultaneous_commits_swap_once(world, people, draft, login):
    _ready(people, draft)
    clients = [people["distributor"], login("distributor")]
    barrier = threading.Barrier(2)

    def press(client):
        barrier.wait(timeout=10)
        return client.post(f"/proposals/{draft}/commit", {"revision": 1})

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(press, clients))

    assert sorted(r.status_code for r in results) == [200, 409], [r.text for r in results]
    assert _slots(world) == SWAPPED_AB
    assert _count(world, "PROPOSAL_COMMITTED") == 1


def test_failure_after_the_first_update_rolls_both_back(world, people, draft):
    _ready(people, draft)
    with world.begin() as connection:
        connection.execute(
            text(
                "CREATE FUNCTION uji_gagal() RETURNS trigger LANGUAGE plpgsql AS "
                "$$ BEGIN RAISE EXCEPTION 'gagal buatan'; END $$"
            )
        )
        connection.execute(
            text(
                "CREATE TRIGGER uji_gagal BEFORE UPDATE OF slot_id ON orders "
                "FOR EACH ROW WHEN (OLD.id = 'PO-B') EXECUTE FUNCTION uji_gagal()"
            )
        )
    try:
        # TestClient meneruskan galat server; di server nyata ini menjadi respons 500.
        with pytest.raises(Exception, match="gagal buatan"):
            _commit(people, draft, key="putus")
    finally:
        with world.begin() as connection:
            connection.execute(text("DROP TRIGGER uji_gagal ON orders"))
            connection.execute(text("DROP FUNCTION uji_gagal()"))

    assert _slots(world) == ORIGINAL_SLOTS
    assert _state(world, draft) == "READY"
    assert _active_holds(world) == {"PO-A", "PO-B"}
    assert _commit(people, draft, key="putus").status_code == 200
    assert _slots(world) == SWAPPED_AB


def test_commit_history_shows_own_schedule_only(world, people, draft):
    _ready(people, draft)
    assert _commit(people, draft).status_code == 200
    path = f"/proposals/{draft}/history"

    everything = people["distributor"].get(path).json()
    assert everything["state"] == "COMMITTED"
    assert [c["order_id"] for c in everything["events"][-1]["changes"]] == ["PO-A", "PO-B"]
    mine = people["toko_b"].get(path).json()["events"]
    assert [c["order_id"] for c in mine[-1]["changes"]] == ["PO-B"]
    assert [e["store_id"] for e in mine if e["action"] == "STORE_DECISION"] == ["store-b"]
    _assert_code(people["toko_c"].get(path), 404, "NOT_FOUND")
