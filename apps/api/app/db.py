"""Koneksi PostgreSQL dengan pemisahan engine `api` vs `worker`.

Catatan:
- Role DB `repasok_worker` tidak boleh memiliki izin menulis `orders`/`slots` (hak tabel di
  migrasi 0002; lihat `infra/postgres/init/00-roles-notes.sql`).
- Jangan panggil layanan eksternal selama baris database terkunci.
"""

from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.config import get_settings


def get_api_database_url() -> str:
    url = get_settings().database_url
    if not url:
        raise RuntimeError(
            "DATABASE_URL belum diatur. Gunakan .env lokal (bukan kredensial di kode)."
        )
    return url


def get_admin_database_url() -> str:
    """URL pemilik skema, untuk rilis, data demo, dan reset. Lokal: sama dengan `DATABASE_URL`."""
    return get_settings().migration_database_url or get_api_database_url()


def get_worker_database_url() -> str:
    url = get_settings().worker_database_url
    if not url:
        raise RuntimeError(
            "WORKER_DATABASE_URL belum diatur. Worker wajib memakai koneksi least-privilege."
        )
    return url


@lru_cache(maxsize=4)
def _engine_for(url: str) -> Engine:
    # hide_parameters: nilai parameter (mis. hash sandi) tidak ikut tercetak di log galat.
    return create_engine(
        url,
        pool_pre_ping=True,
        hide_parameters=True,
        # Pooler mode transaksi (mis. Supabase port 6543) tidak mendukung prepared statement.
        connect_args={"connect_timeout": 5, "prepare_threshold": None},
    )


def get_api_engine() -> Engine:
    return _engine_for(get_api_database_url())


def get_admin_engine() -> Engine:
    return _engine_for(get_admin_database_url())


def get_worker_engine() -> Engine:
    return _engine_for(get_worker_database_url())


def get_api_session() -> Generator[Session, None, None]:
    """Dependency FastAPI: satu sesi per permintaan. Commit dilakukan eksplisit oleh pemanggil."""
    with Session(get_api_engine(), expire_on_commit=False) as session:
        yield session
