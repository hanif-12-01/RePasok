"""Pemeriksaan kesiapan: database, migrasi, hak role, dan pekerja (atau agen saat diminta).

Berbeda dari `GET /health` yang hanya menyatakan proses hidup.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from functools import lru_cache
from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.agent import constants as c
from app.agent.ports import ModelClient
from app.config import get_settings
from app.db import get_api_engine, get_worker_engine
from app.models.entities import WorkerStatus
from app.services.common import utc_now
from app.services.views import as_utc

logger = logging.getLogger("repasok.api")

API_ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def _migration_head() -> str | None:
    config = Config()
    config.set_main_option("script_location", str(API_ROOT / "migrations"))
    return ScriptDirectory.from_config(config).get_current_head()


def _db_role(db: Session) -> str:
    if db.scalar(text("SELECT current_setting('is_superuser')")) == "on":
        return "superuser"
    # Di layanan database terkelola pemilik skema bukan superuser, tetapi tetap berhak penuh.
    owner = db.scalar(
        text(
            "SELECT EXISTS (SELECT 1 FROM pg_tables"
            " WHERE schemaname = 'public' AND pg_has_role(current_user, tableowner, 'USAGE'))"
        )
    )
    return "owner" if owner else "limited"


def _agent_db_role() -> str | None:
    """Hak koneksi agen (`WORKER_DATABASE_URL`), atau `None` bila tidak bisa dipakai."""
    try:
        with Session(get_worker_engine()) as db:
            return _db_role(db)
    except (SQLAlchemyError, RuntimeError) as exc:
        logger.error("koneksi agen gagal: %s", type(exc).__name__)
        return None


def readiness_report(agent_model: ModelClient | None = None) -> dict[str, str | None]:
    settings = get_settings()
    report: dict[str, str | None] = {
        "status": "not_ready",
        "database": "unavailable",
        "migrations": "unknown",
        "db_role": "unknown",
        "worker": "unknown",
        "model_mode": None,
    }
    try:
        with Session(get_api_engine()) as db:
            role = _db_role(db)
            report["database"] = "ok"
            report["db_role"] = role
            current = MigrationContext.configure(db.connection()).get_current_revision()
            if current != _migration_head():
                report["migrations"] = "behind"
                return report
            report["migrations"] = "ok"
            beat = None if settings.agent_on_demand else db.get(WorkerStatus, "agent")
    except (SQLAlchemyError, RuntimeError) as exc:
        logger.error("pemeriksaan kesiapan gagal: %s", type(exc).__name__)
        return report

    agent_role = None
    if settings.agent_on_demand:  # tidak ada pekerja: `api` sendiri yang menjalankan agen
        agent_role = _agent_db_role()
        report["worker"] = "on_demand" if agent_role else "unavailable"
        report["model_mode"] = agent_model.mode if agent_model else None
        ready = bool(agent_role and agent_model)
    else:
        if beat is None:
            report["worker"] = "never_seen"
        else:
            age = utc_now() - as_utc(beat.seen_at)
            report["worker"] = "stale" if age > timedelta(seconds=c.HEARTBEAT_STALE_SECONDS) else "ok"
            report["model_mode"] = beat.model_mode
        ready = report["worker"] == "ok"

    # Di luar komputer pengembang, tidak boleh ada koneksi layanan yang berhak penuh.
    full_access = {role, agent_role} - {"limited", None}
    if full_access and settings.app_env != "local":
        return report
    report["status"] = "ok" if ready else "degraded"
    return report
