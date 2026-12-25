"""Langkah rilis sebelum `api` dan `worker` dijalankan: `python -m app.release`.

Menaikkan skema ke versi terbaru, menutup akses Data API (bila database-nya Supabase), lalu
memberi login pada role `repasok_api` dan `repasok_worker` memakai `API_DB_PASSWORD` dan
`WORKER_DB_PASSWORD`. Aman dijalankan ulang.
Memakai `MIGRATION_DATABASE_URL` (pemilik database); jangan berikan URL itu ke `api`/`worker`.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy import Engine, text

from app.db import get_admin_database_url, get_admin_engine

API_ROOT = Path(__file__).resolve().parents[1]
ROLE_PASSWORD_ENVS = {"repasok_api": "API_DB_PASSWORD", "repasok_worker": "WORKER_DB_PASSWORD"}
MIN_ROLE_PASSWORD_LENGTH = 16
# Supabase membuka tabel `public` ke role ini lewat Data API. Aplikasi tidak memakai jalur itu.
DATA_API_ROLES = ("anon", "authenticated", "service_role")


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


def revoke_data_api_access(engine: Engine, roles: Sequence[str] = DATA_API_ROLES) -> list[str]:
    """Cabut hak tabel dan urutan, termasuk hak bawaan untuk tabel baru. Kembalikan role yang ada."""
    with engine.begin() as connection:
        found = connection.scalars(
            text("SELECT rolname FROM pg_roles WHERE rolname = ANY(:roles) ORDER BY rolname"),
            {"roles": list(roles)},
        ).all()
        driver = connection.connection.driver_connection
        for role in found:
            for kind in (sql.SQL("TABLES"), sql.SQL("SEQUENCES")):
                name = sql.Identifier(role)
                driver.execute(sql.SQL("REVOKE ALL ON ALL {} IN SCHEMA public FROM {}").format(kind, name))
                driver.execute(
                    sql.SQL("ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON {} FROM {}").format(
                        kind, name
                    )
                )
    return list(found)


def tables_hidden_by_rls(engine: Engine) -> list[str]:
    """Tabel ber-RLS tanpa kebijakan: `api` dan `worker` akan melihatnya kosong."""
    with engine.connect() as connection:
        return list(
            connection.scalars(
                text(
                    "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
                    " WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relrowsecurity"
                    " AND NOT EXISTS (SELECT 1 FROM pg_policy p WHERE p.polrelid = c.oid)"
                    " ORDER BY c.relname"
                )
            )
        )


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
    closed = revoke_data_api_access(get_admin_engine())
    if closed:
        print(f"Akses Data API ke tabel dicabut dari: {', '.join(closed)}.")
    hidden = tables_hidden_by_rls(get_admin_engine())
    if hidden:
        raise SystemExit(
            f"RLS aktif tanpa kebijakan pada: {', '.join(hidden)}. api dan worker akan melihat tabel "
            "kosong. Matikan RLS pada tabel itu, lalu jalankan rilis lagi."
        )
    set_role_logins(get_admin_engine(), passwords)
    print("Rilis siap: skema terbaru, login role repasok_api dan repasok_worker terpasang.")


if __name__ == "__main__":
    main()
