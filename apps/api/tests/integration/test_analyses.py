from __future__ import annotations

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.entities import AgentEvent, AgentJob
from app.services.common import utc_now

pytestmark = pytest.mark.integration


def test_queue_status_and_cancel(world, login):
    user = login("distributor")
    body = {"order_id": "PO-A", "goal": "Cari jadwal aman"}
    first = user.post("/analyses", body, key="a1")
    assert first.status_code == 202 and first.json()["status"] == "QUEUED"
    job_id = first.json()["job_id"]
    assert user.post("/analyses", body, key="a1").json() == first.json()
    # Kunci baru, data sama: tetap satu tugas aktif.
    assert user.post("/analyses", body, key="a2").json()["job_id"] == job_id

    with Session(world) as db, db.begin():
        job = db.get(AgentJob, job_id)
        db.add(
            AgentEvent(
                id="evt-1",
                job_id=job_id,
                seq=1,
                stage="READ_CASE",
                input_version=job.input_version,
                tool="read_case",
                result_code="OK",
                payload_redacted={},
                occurred_at=utc_now(),
            )
        )
    status = user.get(f"/analyses/{job_id}").json()
    assert status["stage"] == "READ_CASE" and status["reason_code"] is None
    assert status["proposal_id"] is None
    assert [(t["seq"], t["tool"], t["result_code"]) for t in status["tools"]] == [(1, "read_case", "OK")]

    cancelled = user.post(f"/analyses/{job_id}/cancel")
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "CANCELLED"
    assert user.post(f"/analyses/{job_id}/cancel").json()["status"] == "CANCELLED"
    # Setelah dibatalkan, tugas baru boleh dibuat untuk versi data yang sama.
    assert user.post("/analyses", body).json()["job_id"] != job_id


def test_tools_list_hides_internal_events(world, login):
    user = login("distributor")
    job_id = user.post("/analyses", {"order_id": "PO-A", "goal": "g"}).json()["job_id"]
    names = ["read_case", "model_call", "find_candidates", "commit_proposal", "worker"]
    with Session(world) as db, db.begin():
        for seq, name in enumerate(names, start=1):
            db.add(
                AgentEvent(
                    id=f"evt-{seq}",
                    job_id=job_id,
                    seq=seq,
                    stage=f"S{seq}",
                    input_version="o1:uji",
                    tool=name,
                    result_code="OK",
                    payload_redacted={},
                    occurred_at=utc_now(),
                )
            )
    status = user.get(f"/analyses/{job_id}").json()
    assert [(t["seq"], t["tool"]) for t in status["tools"]] == [(1, "read_case"), (3, "find_candidates")]
    assert status["stage"] == "S5"


def test_data_change_creates_new_job_and_finished_job_is_not_cancellable(world, login):
    user, toko_a = login("distributor"), login("toko_a")
    body = {"order_id": "PO-A", "goal": "g"}
    first = user.post("/analyses", body).json()["job_id"]
    assert toko_a.patch("/orders/PO-A", {"opt_in": False, "expected_revision": 1}).status_code == 200
    second = user.post("/analyses", body).json()["job_id"]
    assert first != second

    with Session(world) as db, db.begin():
        db.execute(update(AgentJob).where(AgentJob.id == second).values(status="COMPLETED"))
    response = user.post(f"/analyses/{second}/cancel")
    assert response.status_code == 409 and response.json()["code"] == "JOB_NOT_CANCELLABLE"
