"""Pemeriksaan kesiapan: database, migrasi, hak role, dan pekerja.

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
from app.config import get_settings
from app.db import get_api_engine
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


def readiness_report() -> dict[str, str | None]:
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
            superuser = db.scalar(text("SELECT current_setting('is_superuser')")) == "on"
            report["database"] = "ok"
            report["db_role"] = "superuser" if superuser else "limited"
            current = MigrationContext.configure(db.connection()).get_current_revision()
            if current != _migration_head():
                report["migrations"] = "behind"
                return report
            report["migrations"] = "ok"
            beat = db.get(WorkerStatus, "agent")
    except (SQLAlchemyError, RuntimeError) as exc:
        logger.error("pemeriksaan kesiapan gagal: %s", type(exc).__name__)
        return report

    if beat is None:
        report["worker"] = "never_seen"
    else:
        age = utc_now() - as_utc(beat.seen_at)
        report["worker"] = "stale" if age > timedelta(seconds=c.HEARTBEAT_STALE_SECONDS) else "ok"
        report["model_mode"] = beat.model_mode

    # Di luar komputer pengembang, `api` tidak boleh berjalan sebagai superuser database.
    if superuser and get_settings().app_env != "local":
        return report
    report["status"] = "ok" if report["worker"] == "ok" else "degraded"
    return report
