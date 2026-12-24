"""Isolasi data antar toko dan antar distributor."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

pytestmark = pytest.mark.integration


def test_store_sees_only_its_own_data(login):
    toko_a, toko_b = login("toko_a"), login("toko_b")
    stocks = toko_a.get("/stocks").json()["items"]
    assert [item["store_id"] for item in stocks] == ["store-a"]
    assert stocks[0]["available"] == 12 and stocks[0]["is_fresh"] is True
    assert [o["id"] for o in toko_a.get("/orders").json()["items"]] == ["PO-A"]
    assert [o["id"] for o in toko_b.get("/orders").json()["items"]] == ["PO-B"]

    response = toko_a.patch("/orders/PO-B", {"opt_in": False, "expected_revision": 1})
    assert response.status_code == 404
    assert toko_b.get("/orders").json()["items"][0]["opt_in"] is True


def test_new_stock_snapshot_stays_in_own_store(login):
    toko_a, toko_b = login("toko_a"), login("toko_b")
    payload = {
        "sku": "SKU-DEMO-01",
        "available": 7,
        "capacity": 30,
        "daily_demand": 5,
        "unit": "unit",
        "measured_at": (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),
        "store_id": "store-b",  # diabaikan: identitas hanya dari sesi
    }
    created = toko_a.post("/stocks", payload)
    assert created.status_code == 201, created.text
    assert created.json()["store_id"] == "store-a" and created.json()["revision"] == 2
    assert toko_a.get("/stocks").json()["items"] == [created.json()]
    assert toko_b.get("/stocks").json()["items"][0]["available"] == 30


def test_stale_and_future_measurements(login):
    toko_a = login("toko_a")
    base = {"sku": "SKU-LAIN", "available": 1, "capacity": 9, "daily_demand": 1, "unit": "unit"}
    old = datetime.now(timezone.utc) - timedelta(hours=25)
    response = toko_a.post("/stocks", {**base, "measured_at": old.isoformat()})
    assert response.status_code == 201 and response.json()["is_fresh"] is False
    future = datetime.now(timezone.utc) + timedelta(hours=1)
    response = toko_a.post("/stocks", {**base, "measured_at": future.isoformat()})
    assert response.status_code == 422 and response.json()["code"] == "MEASURED_AT_IN_FUTURE"


def test_other_distributor_is_out_of_scope(login):
    owner, other = login("distributor"), login("distributor_lain")
    job_id = owner.post("/analyses", {"order_id": "PO-A", "goal": "g"}).json()["job_id"]

    assert other.get("/orders").json() == {"items": []}
    assert other.patch("/orders/PO-A", {"label_status": "LOADED", "expected_revision": 1}).status_code == 404
    assert other.post("/analyses", {"order_id": "PO-A", "goal": "g"}).status_code == 404
    assert other.get(f"/analyses/{job_id}").status_code == 404
    assert other.post(f"/analyses/{job_id}/cancel").status_code == 404
    order = {
        "store_id": "store-a",
        "sku": "SKU-DEMO-01",
        "qty": 1,
        "unit": "unit",
        "slot_id": "slot-a-demo",
        "earliest": "2026-01-01",
        "latest": "2026-01-02",
    }
    assert other.post("/orders", order).status_code == 404
    assert owner.get(f"/analyses/{job_id}").json()["status"] == "QUEUED"
