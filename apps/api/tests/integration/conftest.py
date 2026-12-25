"""Fixture uji integrasi pada PostgreSQL nyata (env `TEST_DATABASE_URL`).

PERINGATAN: skema di database tersebut dihapus dan dibuat ulang. Karena itu nama database
wajib mengandung "test". Tanpa TEST_DATABASE_URL seluruh tes di sini dilewati.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import _engine_for
from app.main import create_app
from app.models.base import Base
from app.models.entities import Membership, User
from app.seed_demo import seed_demo_data
from app.services.common import utc_now
from app.services.security import hash_password

API_ROOT = Path(__file__).resolve().parents[2]
# Sandi khusus database uji sekali pakai.
TEST_PASSWORD = "sandi-uji-integrasi"
API_ROLE = "repasok_api"


@pytest.fixture(scope="session")
def database_url() -> str:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL belum diatur; tes integrasi PostgreSQL dilewati.")
    if "test" not in (make_url(url).database or ""):
        pytest.fail("Tes integrasi menghapus skema: nama database wajib mengandung 'test'.")
    return url


@pytest.fixture(scope="session")
def alembic_config(database_url) -> Config:
    config = Config(str(API_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(API_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def engine(database_url, alembic_config):
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    engine = create_engine(database_url)
    yield engine
    engine.dispose()
    _engine_for(database_url).dispose()


@pytest.fixture
def clean_db(engine, database_url, monkeypatch):
    # Biaya scrypt diturunkan hanya untuk tes (tiap tes membuat beberapa akun).
    monkeypatch.setattr("app.services.security.SCRYPT_P", 1)
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("ALLOW_DEMO_SEED", "true")
    monkeypatch.setenv("DEMO_PASSWORD", TEST_PASSWORD)
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.delenv("MIGRATION_DATABASE_URL", raising=False)
    monkeypatch.setenv("SESSION_SECRET", "rahasia-uji-" + "x" * 32)
    get_settings.cache_clear()
    tables = ", ".join(Base.metadata.tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} CASCADE"))
    yield engine
    get_settings.cache_clear()


def add_account(db: Session, username: str, role: str, distributor_id: str, store_id: str | None) -> None:
    now = utc_now()
    db.add(User(id=f"user-{username}", username=username, password_hash=hash_password(TEST_PASSWORD), created_at=now))
    db.flush()
    db.add(
        Membership(
            id=f"member-{username}",
            user_id=f"user-{username}",
            distributor_id=distributor_id,
            store_id=store_id,
            role=role,
            created_at=now,
        )
    )


@pytest.fixture
def world(clean_db):
    """Data demo ditambah distributor kedua (`distributor_lain`) untuk uji isolasi."""
    seed_demo_data()
    with Session(clean_db) as db, db.begin():
        add_account(db, "distributor_lain", "DISTRIBUTOR", "dist-lain", None)
    return clean_db


class ApiUser:
    """Klien HTTP dengan cookie jar sendiri dan header CSRF/Idempotency otomatis."""

    def __init__(self, username: str) -> None:
        self.client = TestClient(create_app())
        response = self.client.post(
            "/api/v1/auth/login", json={"username": username, "password": TEST_PASSWORD}
        )
        assert response.status_code == 200, response.text
        self.login_response = response
        self.csrf = response.json()["csrf_token"]

    def headers(self, key: str | None = None) -> dict[str, str]:
        return {"X-CSRF-Token": self.csrf, "Idempotency-Key": key or uuid.uuid4().hex}

    def get(self, path: str):
        return self.client.get(f"/api/v1{path}")

    def post(self, path: str, body: dict | None = None, key: str | None = None):
        return self.client.post(f"/api/v1{path}", json=body, headers=self.headers(key))

    def patch(self, path: str, body: dict, key: str | None = None):
        return self.client.patch(f"/api/v1{path}", json=body, headers=self.headers(key))


@pytest.fixture
def login(world, database_url, monkeypatch):
    # Permintaan API memakai role terbatas seperti di server, bukan superuser database uji.
    url = make_url(database_url).update_query_dict({"options": f"-c role={API_ROLE}"})
    monkeypatch.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
    get_settings.cache_clear()
    return ApiUser
