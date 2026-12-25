"""`GET /slots` dan `GET /stores` hanya memuat lingkup distributor pemanggil."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.integration


def test_slots_list_with_order_ids(login):
    owner, other = login("distributor"), login("distributor_lain")
    created = owner.post(
        "/slots",
        {
            "route_id": "RUTE-KUPANG",
            "service": "REGULER",
            "eta_date": "2099-01-05",
            "cutoff_at": "2099-01-04T10:00:00+08:00",
            "cost_idr": 150000,
        },
    ).json()

    items = owner.get("/slots").json()["items"]
    assert {item["id"]: item["order_id"] for item in items} == {
        "slot-a-demo": "PO-A",
        "slot-b-demo": "PO-B",
        "slot-c-demo": "PO-C",
        "slot-d-demo": "PO-D",
        "slot-e-demo": "PO-E",
        "slot-f-demo": "PO-F",
        created["id"]: None,
    }
    assert items[-1] == {**created, "order_id": None}
    assert other.get("/slots").json() == {"items": []}
    assert login("toko_a").get("/slots").status_code == 403


def test_stores_list(login):
    owner, other = login("distributor"), login("distributor_lain")
    assert owner.get("/stores").json() == {
        "items": [{"store_id": f"store-{key}"} for key in "abcdef"]
    }
    assert other.get("/stores").json() == {"items": []}
    assert login("toko_a").get("/stores").status_code == 403
