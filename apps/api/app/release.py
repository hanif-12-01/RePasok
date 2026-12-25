"""Langkah rilis sebelum `api` dan `worker` dijalankan: `python -m app.release`.

Menaikkan skema ke versi terbaru, lalu memberi login pada role `repasok_api` dan
`repasok_worker` memakai `API_DB_PASSWORD` dan `WORKER_DB_PASSWORD`. Aman dijalankan ulang.
Memakai `MIGRATION_DATABASE_URL` (pemilik database); jangan berikan URL itu ke `api`/`worker`.
"""

from __future__ import annotations

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy import Engine

from app.db import get_admin_database_url, get_admin_engine

API_ROOT = Path(__file__).resolve().parents[1]
ROLE_PASSWORD_ENVS = {"repasok_api": "API_DB_PASSWORD", "repasok_worker": "WORKER_DB_PASSWORD"}
MIN_ROLE_PASSWORD_LENGTH = 16


def role_passwords() -> dict[str, str]:
    passwords = {}
    for role, name in ROLE_PASSWORD_ENVS.items():
        value = os.getenv(name, "")
        if len(value) < MIN_ROLE_PASSWORD_LENGTH or value.startswith("CHANGE_ME"):
            raise SystemExit(f"{name} wajib diisi acak, minimal {MIN_ROLE_PASSWORD_LENGTH} karakter.")
        passwords[role] = value
    return passwords


def upgrade_schema(database_url: str) -> None:
    config = Config(str(API_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(API_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.upgrade(config, "head")


def set_role_logins(engine: Engine, passwords: dict[str, str]) -> None:
    with engine.begin() as connection:
        driver = connection.connection.driver_connection
        for role, password in passwords.items():
            # Hash SCRAM dihitung di sisi klien, jadi sandi asli tidak pernah ada di teks SQL.
            verifier = driver.pgconn.encrypt_password(password.encode(), role.encode(), b"scram-sha-256")
            driver.execute(
                sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(
                    sql.Identifier(role), sql.Literal(verifier.decode())
                )
            )


def main() -> None:
    passwords = role_passwords()  # diperiksa sebelum database disentuh
    upgrade_schema(get_admin_database_url())
    set_role_logins(get_admin_engine(), passwords)
    print("Rilis siap: skema terbaru, login role repasok_api dan repasok_worker terpasang.")


if __name__ == "__main__":
    main()
