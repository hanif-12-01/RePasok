"""Perilaku HTTP yang bisa diperiksa tanpa database.

Sesi DB diganti objek kosong: bila kode menyentuh database, tes gagal dengan jelas.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api.deps import require_session_actor
from app.config import get_settings
from app.db import get_api_session
from app.main import create_app
from app.services.auth import SessionActor
from app.services.security import hash_password, verify_password

CSRF = "csrf-uji"


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://x:x@127.0.0.1:1/x")
    monkeypatch.setenv("SESSION_SECRET", "s" * 40)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _client(role: str | None = None) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_api_session] = lambda: object()
    if role:
        actor = SessionActor(
            user_id="user-1",
            distributor_id="dist-1",
            store_id="store-a" if role == "STORE" else None,
            role=role,
            csrf_token=CSRF,
            token_hash="hash",
        )
        app.dependency_overrides[require_session_actor] = lambda: actor
    return TestClient(app)


def _assert_error(response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"code", "message", "trace_id"}
    assert body["code"] == code
    assert body["trace_id"].startswith("req-")


def test_password_hash_roundtrip():
    encoded = hash_password("sandi-uji-rahasia")
    assert encoded.startswith("scrypt$") and "sandi-uji-rahasia" not in encoded
    assert encoded != hash_password("sandi-uji-rahasia")
    assert verify_password("sandi-uji-rahasia", encoded)
    assert not verify_password("salah", encoded)
    assert not verify_password("sandi-uji-rahasia", "rusak")


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/api/v1/auth/me"),
        ("post", "/api/v1/auth/logout"),
        ("get", "/api/v1/stocks"),
        ("post", "/api/v1/stocks"),
        ("get", "/api/v1/slots"),
        ("post", "/api/v1/slots"),
        ("get", "/api/v1/stores"),
        ("get", "/api/v1/orders"),
        ("post", "/api/v1/orders"),
        ("patch", "/api/v1/orders/x"),
        ("post", "/api/v1/analyses"),
        ("get", "/api/v1/analyses/x"),
        ("post", "/api/v1/analyses/x/cancel"),
    ],
)
def test_requires_session(method, path):
    _assert_error(_client().request(method, path), 401, "UNAUTHORIZED")


@pytest.mark.parametrize(
    "method,path",
    [
        ("post", "/api/v1/auth/logout"),
        ("post", "/api/v1/stocks"),
        ("post", "/api/v1/slots"),
        ("post", "/api/v1/orders"),
        ("patch", "/api/v1/orders/x"),
        ("post", "/api/v1/analyses"),
        ("post", "/api/v1/analyses/x/cancel"),
    ],
)
def test_every_mutation_requires_csrf(method, path):
    client = _client("DISTRIBUTOR")
    _assert_error(client.request(method, path), 403, "CSRF_INVALID")
    _assert_error(client.request(method, path, headers={"X-CSRF-Token": "salah"}), 403, "CSRF_INVALID")


@pytest.mark.parametrize(
    "role,method,path",
    [
        ("DISTRIBUTOR", "get", "/api/v1/stocks"),
        ("DISTRIBUTOR", "post", "/api/v1/stocks"),
        ("STORE", "get", "/api/v1/slots"),
        ("STORE", "get", "/api/v1/stores"),
        ("STORE", "post", "/api/v1/slots"),
        ("STORE", "post", "/api/v1/orders"),
        ("STORE", "post", "/api/v1/analyses"),
        ("STORE", "get", "/api/v1/analyses/x"),
        ("STORE", "post", "/api/v1/analyses/x/cancel"),
    ],
)
def test_role_boundaries(role, method, path):
    response = _client(role).request(method, path, headers={"X-CSRF-Token": CSRF})
    _assert_error(response, 403, "FORBIDDEN")


def test_idempotency_key_required():
    response = _client("STORE").post(
        "/api/v1/stocks",
        headers={"X-CSRF-Token": CSRF},
        json={
            "sku": "S",
            "available": 1,
            "capacity": 2,
            "daily_demand": 1,
            "unit": "unit",
            "measured_at": "2026-01-01T00:00:00Z",
        },
    )
    _assert_error(response, 422, "VALIDATION_ERROR")
    assert "Idempotency-Key" in response.json()["message"]


@pytest.mark.parametrize(
    "override",
    [
        {"available": -1},
        {"capacity": 0},
        {"available": 2**31},
        {"measured_at": "2026-01-01T00:00:00"},  # tanpa zona waktu
        {"sku": "   "},
        {"unit": "a\u0000b"},
    ],
)
def test_invalid_stock_input_is_422(override):
    payload = {
        "sku": "S",
        "available": 1,
        "capacity": 2,
        "daily_demand": 1,
        "unit": "unit",
        "measured_at": "2026-01-01T00:00:00Z",
        **override,
    }
    response = _client("STORE").post(
        "/api/v1/stocks", headers={"X-CSRF-Token": CSRF, "Idempotency-Key": "k"}, json=payload
    )
    _assert_error(response, 422, "VALIDATION_ERROR")


def test_login_rejects_non_json_body():
    """Form lintas situs (text/plain) tidak boleh bisa membuat sesi."""
    response = _client().post(
        "/api/v1/auth/login",
        content='{"username":"a","password":"b"}',
        headers={"Content-Type": "text/plain"},
    )
    _assert_error(response, 422, "VALIDATION_ERROR")


def test_unknown_route_and_proposals_keep_error_shape():
    client = _client()
    _assert_error(client.get("/api/v1/tidak-ada"), 404, "NOT_FOUND")
    _assert_error(client.get("/api/v1/proposals/x"), 501, "NOT_IMPLEMENTED")
    assert client.get("/health").json()["status"] == "ok"
