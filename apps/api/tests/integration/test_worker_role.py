"""Hak role `repasok_worker` hasil migrasi 0002, diperiksa apa adanya dan lewat alur worker.

Dipakai `SET ROLE` sehingga sandi/login role se-cluster tidak perlu diubah.
Model pada alur penuh adalah MODEL TIRUAN (MOCK).
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from app.agent.sql_store import SqlAgentStore
from app.agent.worker import run_worker_once
from app.config import get_settings
from app.models.entities import Proposal
from app.models.base import Base
from tests.unit.test_agent_executor import PolicyMockModel

pytestmark = pytest.mark.integration

ROLE = "repasok_worker"
READABLE = {
    "orders",
    "slots",
    "stock_heads",
    "stock_snapshots",
    "holds",
    "proposals",
    "simulation_runs",
    "agent_jobs",
    "agent_events",
    "worker_status",
}
INSERTABLE = {"agent_events", "simulation_runs", "proposals", "input_requests", "worker_status"}
UPDATABLE_COLUMNS = {
    "agent_jobs": {"status", "attempts", "lease_until", "proposal_id", "result_code"},
    "stock_heads": {"updated_at"},
    "worker_status": {"model_mode", "seen_at"},
}


@pytest.fixture
def worker_engine(world, database_url):
    url = make_url(database_url).update_query_dict({"options": f"-c role={ROLE} -c lock_timeout=10000"})
    engine = create_engine(url)
    yield engine
    engine.dispose()


def test_privileges_are_exactly_the_minimum(world):
    with world.connect() as connection:
        assert connection.execute(
            text("SELECT rolsuper, rolcreaterole, rolcreatedb, rolbypassrls FROM pg_roles WHERE rolname = :r"),
            {"r": ROLE},
        ).one() == (False, False, False, False)

        def has(table: str, privilege: str) -> bool:
            return connection.scalar(
                text("SELECT has_table_privilege(:r, :t, :p)"), {"r": ROLE, "t": table, "p": privilege}
            )

        tables = set(Base.metadata.tables)
        assert {t for t in tables if has(t, "SELECT")} == READABLE
        assert {t for t in tables if has(t, "INSERT")} == INSERTABLE
        for privilege in ("UPDATE", "DELETE", "TRUNCATE"):
            assert {t for t in tables if has(t, privilege)} == set(), privilege

        columns = {
            (table.name, column.name)
            for table in Base.metadata.tables.values()
            for column in table.columns
            if connection.scalar(
                text("SELECT has_column_privilege(:r, :t, :c, 'UPDATE')"),
                {"r": ROLE, "t": table.name, "c": column.name},
            )
        }
        assert columns == {(t, c) for t, names in UPDATABLE_COLUMNS.items() for c in names}


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE orders SET slot_id = slot_id",
        "UPDATE orders SET opt_in = false",
        "SELECT id FROM orders FOR UPDATE",
        "DELETE FROM orders",
        "UPDATE slots SET eta_date = eta_date",
        "INSERT INTO slots DEFAULT VALUES",
        "DELETE FROM slots",
        "SELECT * FROM users",
        "SELECT * FROM sessions",
        "CREATE TABLE curang (id int)",
    ],
)
def test_worker_cannot_change_schedules_or_read_accounts(worker_engine, statement):
    with worker_engine.connect() as connection:
        assert connection.scalar(text("SELECT current_user")) == ROLE
        with pytest.raises(ProgrammingError, match="permission denied"):
            connection.execute(text(statement))


def test_worker_flow_runs_under_the_migrated_grants(world, worker_engine, login):
    job_id = login("distributor").post("/analyses", {"order_id": "PO-A", "goal": "g"}).json()["job_id"]
    settings = get_settings()
    store = SqlAgentStore(
        worker_engine, timezone_name=settings.default_timezone, policy_version=settings.policy_version
    )
    outcome = run_worker_once(store, PolicyMockModel(), policy_version=settings.policy_version)
    assert (outcome.status, outcome.result_code) == ("COMPLETED", "DRAFT_CREATED")
    assert store.get_job(job_id).proposal_id == outcome.proposal_id
    with Session(world) as db:
        assert db.scalars(select(Proposal.state)).all() == ["DRAFT"]
