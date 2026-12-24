"""`GET /proposals` dan penunjuk tugas pengganti, dengan draf dari MODEL TIRUAN (MOCK)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tests.integration.test_proposals import (  # noqa: F401 - fixture
    _active_holds,
    _decide,
    _expire,
    _publish,
    _ready,
    draft,
    people,
    store,
    worker_engine,
    worker_url,
)

pytestmark = pytest.mark.integration


def _ids(user) -> list[str]:
    response = user.get("/proposals")
    assert response.status_code == 200, response.text
    return [item["proposal_id"] for item in response.json()["items"]]


def test_list_follows_role_and_publication(world, login, people, draft):  # noqa: F811
    outsider = login("distributor_lain")
    assert _ids(people["distributor"]) == [draft]
    assert _ids(outsider) == []
    assert _ids(people["toko_a"]) == []  # draf belum diterbitkan

    assert _publish(people, draft).status_code == 200
    assert _ids(people["toko_a"]) == _ids(people["toko_b"]) == [draft]
    assert _ids(people["toko_c"]) == [] and _ids(outsider) == []


def test_list_items_match_detail_without_other_store_data(people, draft):  # noqa: F811
    _publish(people, draft)
    for name in ("distributor", "toko_a"):
        item = people[name].get("/proposals").json()["items"][0]
        assert item.pop("published_at")
        assert item == people[name].get(f"/proposals/{draft}").json()
    body = people["toko_a"].get("/proposals").text
    assert "PO-B" not in body and "store-b" not in body and "job_id" not in body
    impact = people["distributor"].get(f"/proposals/{draft}").json()["my_impact"]
    assert people["distributor"].get(f"/analyses/{impact['job_id']}").json()["proposal_id"] == draft


def test_list_expires_overdue_proposals_and_releases_holds(world, people, draft):  # noqa: F811
    _publish(people, draft)
    _expire(world, draft)
    assert people["toko_b"].get("/proposals").json()["items"][0]["state"] == "EXPIRED"
    assert _active_holds(world) == set()


def test_list_stays_visible_after_commit(people, draft):  # noqa: F811
    _ready(people, draft)
    done = people["distributor"].post(f"/proposals/{draft}/commit", {"revision": 1})
    assert done.status_code == 200, done.text
    for name in ("distributor", "toko_a", "toko_b"):
        assert people[name].get("/proposals").json()["items"][0]["state"] == "COMMITTED"


def test_list_requires_session(people):  # noqa: F811
    people["toko_a"].client.cookies.clear()
    assert people["toko_a"].get("/proposals").status_code == 401


def test_stale_and_superseded_jobs_point_to_latest_job(people, draft):  # noqa: F811
    distributor = people["distributor"]
    body = {"order_id": "PO-A", "goal": "FIND_SAFE_SWAP"}
    stock = {
        "sku": "SKU-DEMO-01", "available": 30, "capacity": 40, "daily_demand": 5, "unit": "unit",
        "measured_at": (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),
    }  # fmt: skip
    first = _job_of(distributor, draft)
    assert first["replacement_job_id"] is None and first["model_mode"] == "MOCK"

    assert people["toko_b"].post("/stocks", stock).status_code == 201  # draf menjadi STALE
    second_id = distributor.post("/analyses", body).json()["job_id"]  # tugas aktif yang sama
    first = distributor.get(f"/analyses/{first['job_id']}").json()
    assert (first["proposal_state"], first["replacement_job_id"]) == ("STALE", second_id)

    assert people["toko_a"].post("/stocks", {**stock, "daily_demand": 4}).status_code == 201
    third_id = distributor.post("/analyses", body).json()["job_id"]
    second = distributor.get(f"/analyses/{second_id}").json()
    assert (second["reason_code"], second["replacement_job_id"]) == ("SUPERSEDED_BY_NEW_DATA", third_id)
    # Tugas pertama langsung menunjuk yang terbaru, bukan rantai.
    assert distributor.get(f"/analyses/{first['job_id']}").json()["replacement_job_id"] == third_id
    assert distributor.get(f"/analyses/{third_id}").json()["replacement_job_id"] is None


def _job_of(distributor, proposal_id: str) -> dict:
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.db import get_api_engine
    from app.models.entities import AgentJob

    with Session(get_api_engine()) as db:
        job_id = db.scalar(select(AgentJob.id).where(AgentJob.proposal_id == proposal_id))
    return distributor.get(f"/analyses/{job_id}").json()


@pytest.mark.parametrize(
    "change,code",
    [
        ({"eta_date": "2020-01-01", "cutoff_at": "2019-12-31T10:00:00+08:00"}, "ETA_IN_PAST"),
        ({"cutoff_at": "2099-01-06T00:30:00+08:00"}, "INVALID_CUTOFF"),
    ],
)
def test_slot_dates_must_make_sense(login, change, code):
    slot = {
        "route_id": "R", "service": "S", "cost_idr": 1,
        "eta_date": "2099-01-05", "cutoff_at": "2099-01-04T10:00:00+08:00",
    }  # fmt: skip
    response = login("distributor").post("/slots", {**slot, **change})
    assert (response.status_code, response.json()["code"]) == (422, code)


def test_order_slot_must_fall_inside_store_window(login):
    distributor = login("distributor")
    slot_id = distributor.post(
        "/slots",
        {
            "route_id": "R", "service": "S", "cost_idr": 1,
            "eta_date": "2099-01-05", "cutoff_at": "2099-01-04T10:00:00+08:00",
        },
    ).json()["id"]  # fmt: skip
    order = {
        "store_id": "store-a", "sku": "SKU-LAIN", "qty": 1, "unit": "dus",
        "slot_id": slot_id, "earliest": "2099-01-01", "latest": "2099-01-04",
    }  # fmt: skip
    response = distributor.post("/orders", order)
    assert (response.status_code, response.json()["code"]) == (422, "ETA_OUTSIDE_WINDOW")
    assert distributor.post("/orders", {**order, "latest": "2099-01-05"}).status_code == 201
