"""Pembacaan konfigurasi berbasis variabel lingkungan (Python stdlib murni).

Selaras dengan Draf Teknis 0.1 hlm. 11:
- `api` memakai `DATABASE_URL` dan `SESSION_SECRET` (tanpa `GEMINI_API_KEY`).
- `worker` memakai `WORKER_DATABASE_URL`, `GEMINI_API_KEY`, dan `GEMINI_MODEL`.
- Dengan `AGENT_ON_DEMAND=true` tidak ada proses `worker`: `api` juga membutuhkan variabel `worker`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    app_env: str
    allow_demo_seed: bool
    default_timezone: str
    policy_version: str
    database_url: str | None
    # Pemilik skema; hanya untuk rilis, data demo, dan reset. Jangan diberikan ke `api`/`worker`.
    migration_database_url: str | None
    worker_database_url: str | None
    session_secret: str | None
    allowed_origins: tuple[str, ...]
    gemini_api_key: str | None
    gemini_model: str
    # `api` menjalankan agen sendiri saat diminta, untuk server tanpa pekerja terus-menerus.
    agent_on_demand: bool


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _parse_origins(raw: str | None) -> tuple[str, ...]:
    if not raw:
        return ("http://localhost:3000",)
    return tuple(item.strip() for item in raw.split(",") if item.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings(
        app_env=os.getenv("APP_ENV", "local"),
        allow_demo_seed=_parse_bool(os.getenv("ALLOW_DEMO_SEED"), default=False),
        default_timezone=os.getenv("DEFAULT_TIMEZONE", "Asia/Makassar"),
        policy_version=os.getenv("POLICY_VERSION", "v0.1-draft"),
        database_url=os.getenv("DATABASE_URL") or None,
        migration_database_url=os.getenv("MIGRATION_DATABASE_URL") or None,
        worker_database_url=os.getenv("WORKER_DATABASE_URL") or None,
        session_secret=os.getenv("SESSION_SECRET") or None,
        allowed_origins=_parse_origins(os.getenv("ALLOWED_ORIGINS")),
        gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
        # Dipilih dari uji langsung 25 Des 2026: model Flash yang lebih besar kehabisan 60 detik.
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        agent_on_demand=_parse_bool(os.getenv("AGENT_ON_DEMAND"), default=False),
    )
