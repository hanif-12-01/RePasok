from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.main import create_app
from app.models.entities import AuthSession
from app.services.common import utc_now

from .conftest import TEST_PASSWORD

pytestmark = pytest.mark.integration


def test_login_me_logout(world, login):
    user = login("toko_a")
    body = user.login_response.json()
    assert body == {
        "user_id": "user-toko_a",
        "role": "STORE",
        "store_id": "store-a",
        "distributor_id": "dist-demo",
        "csrf_token": user.csrf,
    }
    cookie = user.login_response.headers["set-cookie"].lower()
    assert "repasok_session=" in cookie and "httponly" in cookie and "samesite=lax" in cookie
    assert "secure" not in cookie

    token = user.client.cookies["repasok_session"]
    with Session(world) as db:
        stored = db.scalars(select(AuthSession.token_hash)).all()
    assert stored and token not in stored

    assert user.get("/auth/me").json() == body
    assert user.post("/auth/logout").status_code == 204
    user.client.cookies.set("repasok_session", token)
    assert user.get("/auth/me").status_code == 401


def test_bad_credentials(world):
    client = TestClient(create_app())
    for username, password in [("toko_a", "salah-sekali"), ("tidak_ada", TEST_PASSWORD)]:
        response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
        assert response.status_code == 401
        assert response.json()["code"] == "INVALID_CREDENTIALS"
        assert "set-cookie" not in response.headers


def test_cookie_is_secure_outside_local(world, monkeypatch):
    monkeypatch.setenv("APP_ENV", "demo")
    get_settings.cache_clear()
    response = TestClient(create_app()).post(
        "/api/v1/auth/login", json={"username": "distributor", "password": TEST_PASSWORD}
    )
    assert response.status_code == 200
    assert "secure" in response.headers["set-cookie"].lower()


def test_expired_session_is_rejected(world, login):
    user = login("distributor")
    with Session(world) as db, db.begin():
        db.execute(update(AuthSession).values(expires_at=utc_now() - timedelta(seconds=1)))
    assert user.get("/auth/me").status_code == 401


def test_csrf_token_of_another_session_is_rejected(world, login):
    first, second = login("distributor"), login("distributor")
    response = first.client.post(
        "/api/v1/analyses",
        json={"order_id": "PO-A", "goal": "g"},
        headers={"X-CSRF-Token": second.csrf, "Idempotency-Key": "k"},
    )
    assert response.status_code == 403
    assert response.json()["code"] == "CSRF_INVALID"
