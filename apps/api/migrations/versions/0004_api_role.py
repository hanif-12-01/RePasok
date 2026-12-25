"""Role least-privilege `repasok_api` untuk proses `api`.

Revision ID: 0004_api_role
Revises: 0003_worker_status

Seperti `repasok_worker`, role dibuat tanpa login; kata sandinya dipasang oleh
`python -m app.release`, tidak pernah di migrasi. Role ini hanya membaca dan mengubah data:
tanpa DDL, tanpa TRUNCATE, dan tanpa membuat akun.
"""

from __future__ import annotations

from alembic import op

revision = "0004_api_role"
down_revision = "0003_worker_status"
branch_labels = None
depends_on = None

ROLE = "repasok_api"
GRANTS = (
    (
        "SELECT",
        "alembic_version, users, memberships, sessions, stock_heads, stock_snapshots, slots, "
        "orders, agent_jobs, agent_events, simulation_runs, proposals, holds, decisions, "
        "input_requests, audit_events, requests, worker_status",
    ),
    (
        "INSERT",
        "sessions, stock_heads, stock_snapshots, slots, orders, agent_jobs, holds, "
        "decisions, audit_events, requests",
    ),
    # Termasuk yang hanya dikunci (`SELECT ... FOR UPDATE/SHARE` mensyaratkan hak UPDATE).
    ("UPDATE", "stock_heads, slots, orders, agent_jobs, proposals, holds, input_requests, requests"),
    ("DELETE", "sessions, requests"),
)


def upgrade() -> None:
    # Role berlaku se-cluster; abaikan bila database lain sudah membuatnya lebih dulu.
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '{ROLE}') THEN
                CREATE ROLE {ROLE} NOLOGIN;
            END IF;
        EXCEPTION WHEN duplicate_object OR unique_violation THEN
            NULL;
        END $$
        """
    )
    op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {ROLE}")
    op.execute(f"GRANT USAGE ON SCHEMA public TO {ROLE}")
    for privilege, tables in GRANTS:
        op.execute(f"GRANT {privilege} ON {tables} TO {ROLE}")


def downgrade() -> None:
    op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {ROLE}")
    op.execute(f"REVOKE USAGE ON SCHEMA public FROM {ROLE}")
