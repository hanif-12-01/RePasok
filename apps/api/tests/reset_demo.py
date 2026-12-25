"""Kosongkan database uji lalu isi ulang data demo: `python -m tests.reset_demo`.

Hanya untuk APP_ENV=local dan database yang namanya mengandung "test".
"""

from __future__ import annotations

from sqlalchemy import text

from app.config import get_settings
from app.db import get_admin_engine
from app.models.base import Base
from app.models import entities  # noqa: F401 - mendaftarkan tabel
from app.seed_demo import seed_demo_data


def main() -> None:
    engine = get_admin_engine()
    if get_settings().app_env != "local" or "test" not in (engine.url.database or ""):
        raise SystemExit('Ditolak: hanya APP_ENV=local dan database bernama "...test...".')
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {', '.join(Base.metadata.tables)} CASCADE"))
    seed_demo_data()


if __name__ == "__main__":
    main()
