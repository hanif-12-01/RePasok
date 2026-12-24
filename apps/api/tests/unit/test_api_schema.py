"""Migrasi 0001 (SQL offline) harus selaras dengan model, tanpa database."""

from __future__ import annotations

import io
import re
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_mock_engine

from app.models import entities as _entities  # noqa: F401
from app.models.base import Base

API_ROOT = Path(__file__).resolve().parents[2]
OFFLINE_URL = "postgresql+psycopg://x:x@127.0.0.1:1/x"


def _offline_sql(direction: str, revision: str) -> str:
    buffer = io.StringIO()
    config = Config(str(API_ROOT / "alembic.ini"), output_buffer=buffer)
    config.set_main_option("script_location", str(API_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", OFFLINE_URL)
    getattr(command, direction)(config, revision, sql=True)
    return buffer.getvalue()


def _schema_items(sql: str) -> set[str]:
    """Pecah DDL menjadi butir per tabel (kolom/constraint), indeks, dan ALTER TABLE."""
    items: set[str] = set()
    for statement in sql.split(";"):
        statement = "\n".join(
            line for line in statement.splitlines() if not line.startswith("--")
        ).strip()
        table = re.match(r"CREATE TABLE (\w+) \((.*)\)$", statement, re.S)
        if table:
            name, body = table.groups()
            if name != "alembic_version":
                items.add(f"TABLE {name}")
                items.update(
                    f"{name}: {line.strip().rstrip(',')}" for line in body.splitlines() if line.strip()
                )
        elif statement.startswith(("CREATE INDEX", "CREATE UNIQUE INDEX", "ALTER TABLE")):
            items.add(" ".join(statement.split()))
    return items


def _model_sql() -> str:
    statements: list[str] = []
    engine = create_mock_engine(
        OFFLINE_URL, lambda ddl, *_a, **_k: statements.append(str(ddl.compile(dialect=engine.dialect)))
    )
    Base.metadata.create_all(engine, checkfirst=False)
    return ";\n".join(statement.strip() for statement in statements)


def test_migration_matches_models():
    migration = _schema_items(_offline_sql("upgrade", "head"))
    models = _schema_items(_model_sql())
    assert models - migration == set(), "Ada di model, tidak ada di migrasi"
    assert migration - models == set(), "Ada di migrasi, tidak ada di model"


def test_required_schema_rules_are_rendered():
    sql = _offline_sql("upgrade", "head")
    assert "UNIQUE NULLS NOT DISTINCT (user_id, distributor_id, store_id)" in sql
    assert "UNIQUE (slot_id) DEFERRABLE INITIALLY IMMEDIATE" in sql
    for table in ("users", "sessions", "input_requests"):
        assert f"CREATE TABLE {table} (" in sql


def test_downgrade_drops_every_table():
    sql = _offline_sql("downgrade", "head:base")
    for table in Base.metadata.tables:
        assert f"DROP TABLE {table};" in sql
