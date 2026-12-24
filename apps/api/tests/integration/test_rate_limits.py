"""Batas laju login dan analisis (`429 RATE_LIMITED`)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.main import create_app
from app.models.entities import AgentJob, IdempotencyRequest
from app.services.rate_limit import AttemptLimiter
from tests.integration.conftest import TEST_PASSWORD

pytestmark = pytest.mark.integration


def test_login_is_blocked_after_repeated_failures(world, monkeypatch):
    clock = [0.0]
    monkeypatch.setattr("app.api.v1.auth.login_limiter", AttemptLimiter(3, 60, lambda: clock[0]))
    client = TestClient(create_app())

    def attempt(username: str, password: str):
        return client.post("/api/v1/auth/login", json={"username": username, "password": password})

    # Login yang berhasil menghapus hitungan.
    assert [attempt("toko_a", p).status_code for p in ("x", "x", TEST_PASSWORD)] == [401, 401, 200]
    assert [attempt("toko_a", "x").status_code for _ in range(3)] == [401, 401, 401]

    blocked = attempt(" toko_a ", TEST_PASSWORD)  # sandi benar pun menunggu; spasi tidak mengelabui
    assert blocked.status_code == 429
    assert (blocked.json()["code"], blocked.headers["Retry-After"]) == ("RATE_LIMITED", "60")
    assert "set-cookie" not in blocked.headers
    assert attempt("toko_b", TEST_PASSWORD).status_code == 200

    clock[0] = 60.0
    assert attempt("toko_a", TEST_PASSWORD).status_code == 200


def test_new_analyses_are_limited_per_distributor_and_hour(world, login, monkeypatch):
    monkeypatch.setattr("app.api.v1.analyses.MAX_ANALYSES_PER_HOUR", 2)
    user = login("distributor")

    def start(goal: str, key: str | None = None):
        return user.post("/analyses", {"order_id": "PO-A", "goal": goal}, key=key)

    first = start("g1")
    assert (first.status_code, start("g2").status_code) == (202, 202)
    blocked = start("g3", key="ditolak")
    assert (blocked.status_code, blocked.json()["code"]) == (429, "RATE_LIMITED")
    assert 3500 < int(blocked.headers["Retry-After"]) <= 3601
    # Tugas aktif yang sama tidak memakai jatah baru.
    assert start("g1").json()["job_id"] == first.json()["job_id"]

    with Session(world) as db, db.begin():
        assert db.scalar(select(func.count()).select_from(AgentJob)) == 2
        assert not db.scalar(
            select(func.count())
            .select_from(IdempotencyRequest)
            .where(IdempotencyRequest.idempotency_key == "ditolak")
        )
        db.execute(update(AgentJob).values(created_at=AgentJob.created_at - func.make_interval(0, 0, 0, 0, 1)))
    assert start("g3", key="ditolak").status_code == 202  # kunci yang sama boleh dicoba lagi
