"""Persiapan server: hak role `repasok_api`, `/ready`, login role saat rilis, dan reset demo."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from app import release, reset_demo
from app.agent.sql_store import SqlAgentStore
from app.config import get_settings
from app.models.base import Base
from app.models.entities import AgentJob, Order, Slot
from app.seed_demo import DEMO_STORES, seed_demo_data
from app.services import readiness
from app.services.common import utc_now

from .conftest import API_ROLE, ApiUser

pytestmark = pytest.mark.integration

ALL = set(Base.metadata.tables)
INSERTABLE = {
    "sessions", "stock_heads", "stock_snapshots", "slots", "orders", "agent_jobs", "holds",
    "decisions", "audit_events", "requests",
}
UPDATABLE = {"stock_heads", "slots", "orders", "agent_jobs", "proposals", "holds", "input_requests", "requests"}
DELETABLE = {"sessions", "requests"}


def as_role(database_url: str, role: str) -> str:
    url = make_url(database_url).update_query_dict({"options": f"-c role={role}"})
    return url.render_as_string(hide_password=False)


def use_database(monkeypatch, url: str, app_env: str = "local") -> None:
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("APP_ENV", app_env)
    get_settings.cache_clear()


def beat(database_url: str, at) -> None:
    engine = create_engine(as_role(database_url, "repasok_worker"))
    try:
        SqlAgentStore(engine, timezone_name="Asia/Makassar", policy_version="v").heartbeat(at, "MOCK")
    finally:
        engine.dispose()


def test_api_role_privileges_are_exactly_the_minimum(world):
    with world.connect() as connection:
        assert connection.execute(
            text("SELECT rolsuper, rolcreaterole, rolcreatedb, rolbypassrls FROM pg_roles WHERE rolname = :r"),
            {"r": API_ROLE},
        ).one() == (False, False, False, False)

        def having(privilege: str) -> set[str]:
            return {
                table
                for table in ALL
                if connection.scalar(
                    text("SELECT has_table_privilege(:r, :t, :p)"),
                    {"r": API_ROLE, "t": table, "p": privilege},
                )
            }

        assert having("SELECT") == ALL
        assert having("INSERT") == INSERTABLE
        assert having("UPDATE") == UPDATABLE
        assert having("DELETE") == DELETABLE
        assert having("TRUNCATE") == set()


@pytest.mark.parametrize(
    "statement",
    [
        "CREATE TABLE curang (id int)",
        "DROP TABLE orders",
        "TRUNCATE orders",
        "DELETE FROM orders",
        "DELETE FROM audit_events",
        "UPDATE users SET password_hash = 'x'",
        "UPDATE memberships SET role = 'DISTRIBUTOR'",
        "INSERT INTO users DEFAULT VALUES",
        "CREATE ROLE penyusup",
    ],
)
def test_api_role_cannot_change_schema_or_accounts(world, database_url, statement):
    engine = create_engine(as_role(database_url, API_ROLE))
    try:
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT current_user")) == API_ROLE
            with pytest.raises(ProgrammingError):
                connection.execute(text(statement))
    finally:
        engine.dispose()


def test_ready_follows_the_worker(login, database_url):
    client = login("distributor").client

    def ready():
        response = client.get("/api/v1/ready")
        return response.status_code, response.json()

    with Session(create_engine(database_url)) as db, db.begin():
        db.execute(text("DELETE FROM worker_status"))
    code, body = ready()
    assert (code, body["status"], body["worker"], body["db_role"], body["migrations"]) == (
        200, "degraded", "never_seen", "limited", "ok",
    )

    beat(database_url, utc_now())
    code, body = ready()
    assert (code, body["status"], body["worker"], body["model_mode"]) == (200, "ok", "ok", "MOCK")

    beat(database_url, utc_now() - timedelta(minutes=10))
    assert ready()[1]["worker"] == "stale"


def test_ready_refuses_superuser_outside_local(world, database_url, monkeypatch):
    client = ApiUser("distributor").client
    beat(database_url, utc_now())

    use_database(monkeypatch, database_url, app_env="demo")
    response = client.get("/api/v1/ready")
    assert (response.status_code, response.json()["db_role"]) == (503, "superuser")

    use_database(monkeypatch, as_role(database_url, API_ROLE), app_env="demo")
    response = client.get("/api/v1/ready")
    assert (response.status_code, response.json()["status"]) == (200, "ok")


def test_ready_refuses_old_schema_and_missing_database(login, database_url, monkeypatch):
    client = login("distributor").client
    monkeypatch.setattr(readiness, "_migration_head", lambda: "belum_diterapkan")
    response = client.get("/api/v1/ready")
    assert (response.status_code, response.json()["migrations"]) == (503, "behind")

    use_database(monkeypatch, "postgresql+psycopg://x:y@127.0.0.1:1/repasok_test")
    response = client.get("/api/v1/ready")
    assert (response.status_code, response.json()["database"]) == (503, "unavailable")


def test_release_gives_a_role_a_working_login(engine, database_url):
    # Role sementara: sandi role asli berlaku se-cluster dan tidak boleh diubah oleh tes.
    role, password = "repasok_uji_rilis", "sandi-uji-rilis-sekali-pakai"
    with engine.begin() as connection:
        connection.execute(text(f"DROP ROLE IF EXISTS {role}"))
        connection.execute(text(f"CREATE ROLE {role} NOLOGIN"))
    try:
        release.upgrade_schema(database_url)
        release.set_role_logins(engine, {role: password})
        url = make_url(database_url).set(username=role, password=password)
        login_engine = create_engine(url)
        with login_engine.connect() as connection:
            assert connection.scalar(text("SELECT current_user")) == role
        login_engine.dispose()
        wrong = create_engine(url.set(password="salah"))
        with pytest.raises(OperationalError):
            wrong.connect()
        wrong.dispose()
    finally:
        with engine.begin() as connection:
            connection.execute(text(f"DROP ROLE IF EXISTS {role}"))


def test_reset_restores_demo_data_and_keeps_sessions(clean_db):
    seed_demo_data()
    user = ApiUser("distributor")
    assert user.post("/analyses", {"order_id": "PO-A", "goal": "g"}).status_code == 202
    with Session(clean_db) as db, db.begin():
        db.execute(text("UPDATE slots SET cutoff_at = now() - interval '3 days', revision = 7"))

    reset_demo.reset_demo_data()

    with Session(clean_db) as db:
        assert db.scalar(select(func.count()).select_from(AgentJob)) == 0
        assert db.scalar(select(func.count()).select_from(Order)) == len(DEMO_STORES)
        assert all(s.cutoff_at > utc_now() and s.revision == 1 for s in db.scalars(select(Slot)))
    assert user.get("/auth/me").status_code == 200


def test_periodic_reset_only_touches_expired_data(clean_db):
    seed_demo_data()
    user = ApiUser("distributor")
    assert user.post("/analyses", {"order_id": "PO-A", "goal": "g"}).status_code == 202

    def jobs() -> int:
        with Session(clean_db) as db:
            return db.scalar(select(func.count()).select_from(AgentJob))

    reset_demo.main(["--yes", "--jika-kedaluwarsa"])
    assert jobs() == 1  # masih berlaku: pekerjaan penguji tidak dihapus

    with Session(clean_db) as db, db.begin():
        db.execute(text("UPDATE slots SET cutoff_at = now() - interval '1 minute'"))
    reset_demo.main(["--yes", "--jika-kedaluwarsa"])
    assert jobs() == 0
    assert not reset_demo.demo_expired()


def test_reset_refuses_other_distributors(world):
    with pytest.raises(RuntimeError, match="di luar distributor demo"):
        reset_demo.reset_demo_data()
    with Session(world) as db:
        assert db.scalar(select(func.count()).select_from(Order)) == len(DEMO_STORES)


def test_reset_needs_explicit_confirmation():
    with pytest.raises(SystemExit, match="--yes"):
        reset_demo.main([])
