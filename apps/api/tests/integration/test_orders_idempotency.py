from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import Slot

pytestmark = pytest.mark.integration

SLOT = {
    "route_id": "RUTE-KUPANG",
    "service": "REGULER",
    "eta_date": "2027-01-05",
    "cutoff_at": "2027-01-04T10:00:00+08:00",
    "cost_idr": 150000,
}


def _slot_count(engine) -> int:
    with Session(engine) as db:
        return db.scalar(select(func.count()).select_from(Slot))


def test_replay_returns_stored_response_and_conflict_on_different_body(world, login):
    user = login("distributor")
    before = _slot_count(world)
    first = user.post("/slots", SLOT, key="kunci-1")
    again = user.post("/slots", SLOT, key="kunci-1")
    assert first.status_code == again.status_code == 201
    assert first.json() == again.json()
    assert first.json()["cutoff_at"] == "2027-01-04T02:00:00Z"
    assert _slot_count(world) == before + 1

    changed = user.post("/slots", {**SLOT, "cost_idr": 1}, key="kunci-1")
    assert changed.status_code == 409 and changed.json()["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert _slot_count(world) == before + 1


def test_concurrent_requests_with_same_key_create_one_row(world, login):
    users = [login("distributor"), login("distributor")]
    before = _slot_count(world)
    for attempt in range(5):
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda u: u.post("/slots", SLOT, key=f"bersamaan-{attempt}"), users))
        assert [r.status_code for r in responses] == [201, 201], [r.text for r in responses]
        assert responses[0].json() == responses[1].json()
    assert _slot_count(world) == before + 5


def test_order_creation_and_patch_rules(login):
    distributor, toko_a = login("distributor"), login("toko_a")
    slot_id = distributor.post("/slots", SLOT).json()["id"]
    order = {
        "store_id": "store-a",
        "sku": "SKU-DEMO-01",
        "qty": 5,
        "unit": "unit",
        "slot_id": slot_id,
        "earliest": "2027-01-01",
        "latest": "2027-01-07",
    }
    created = distributor.post("/orders", order)
    assert created.status_code == 201, created.text
    item = created.json()
    assert item["status"] == "ALLOCATED" and item["opt_in"] is False and item["revision"] == 1
    assert item["slot"]["id"] == slot_id

    taken = distributor.post("/orders", {**order, "store_id": "store-b"})
    assert taken.status_code == 409 and taken.json()["code"] == "SLOT_TAKEN"

    path = f"/orders/{item['id']}"
    assert toko_a.patch(path, {"label_status": "PAID", "expected_revision": 1}).status_code == 403
    assert distributor.patch(path, {"opt_in": True, "expected_revision": 1}).status_code == 403
    assert toko_a.patch(path, {"expected_revision": 1}).status_code == 422

    body = {"opt_in": True, "expected_revision": 1}
    opted = toko_a.patch(path, body, key="opt")
    assert opted.status_code == 200 and opted.json()["revision"] == 2
    # Ulangan kunci yang sama memutar respons lama, bukan 409 versi.
    assert toko_a.patch(path, body, key="opt").json() == opted.json()
    # Kunci yang sama untuk objek lain ditolak.
    assert toko_a.patch("/orders/PO-A", body, key="opt").status_code == 409

    stale = distributor.patch(path, {"label_status": "PAID", "expected_revision": 1}, key="lbl")
    assert stale.status_code == 409 and stale.json()["code"] == "VERSION_CONFLICT"
    # Permintaan gagal tidak menghabiskan kunci.
    fixed = distributor.patch(path, {"label_status": "PAID", "expected_revision": 2}, key="lbl")
    assert fixed.status_code == 200 and fixed.json()["status"] == "PAID" and fixed.json()["revision"] == 3
    same = distributor.patch(path, {"label_status": "PAID", "expected_revision": 3})
    assert same.json()["revision"] == 3
