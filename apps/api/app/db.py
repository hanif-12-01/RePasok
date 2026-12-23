"""Kerangka koneksi PostgreSQL dengan pemisahan engine `api` vs `worker`.

TODO sebelum implementasi nyata:
- Aktifkan pool koneksi SQLAlchemy 2.x setelah dependensi diinstal.
- Pastikan role DB `worker` tidak memiliki izin menulis kolom jadwal pada `orders`/`slots`.
- Pastikan tidak ada pemanggilan layanan eksternal selama baris database terkunci.
"""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from app.config import get_settings


def get_api_database_url() -> str:
    url = get_settings().database_url
    if not url:
        raise RuntimeError(
            "DATABASE_URL belum diatur. Gunakan .env lokal (bukan kredensial di kode)."
        )
    return url


def get_worker_database_url() -> str:
    url = get_settings().worker_database_url
    if not url:
        raise RuntimeError(
            "WORKER_DATABASE_URL belum diatur. Worker wajib memakai koneksi least-privilege."
        )
    return url


def get_api_session() -> Generator[Any, None, None]:
    """Dependency FastAPI placeholder untuk sesi DB API."""
    raise NotImplementedError(
        "Setup awal: sesi SQLAlchemy API belum dihubungkan ke PostgreSQL."
    )
