"""Role least-privilege `repasok_worker` dan haknya (Draf Teknis 0.1 hlm. 4 & 11).

Revision ID: 0002_worker_grants
Revises: 0001_initial_schema

Role dibuat tanpa login bila belum ada; kata sandinya diberikan terpisah
(`infra/postgres/init/01-worker-role.sh`), tidak pernah di migrasi.
Daftar hak mengikuti kebutuhan `app/agent/sql_store.py`. Worker tidak boleh menulis
`orders` atau `slots`, dan tidak boleh membaca akun maupun sesi.
"""

from __future__ import annotations

from alembic import op

revision = "0002_worker_grants"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

ROLE = "repasok_worker"
GRANTS = (
    (
        "SELECT",
        "orders, slots, stock_heads, stock_snapshots, holds, proposals, "
        "simulation_runs, agent_jobs, agent_events",
    ),
    ("INSERT", "agent_events, simulation_runs, proposals, input_requests"),
    ("UPDATE (status, attempts, lease_until, proposal_id, result_code)", "agent_jobs"),
    # Hanya agar `SELECT ... FOR SHARE` diizinkan; kolom ini tidak pernah ditulis worker.
    ("UPDATE (updated_at)", "stock_heads"),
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
    # Role tidak dihapus: bisa masih dipakai database lain di cluster yang sama.
    op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {ROLE}")
    op.execute(f"REVOKE USAGE ON SCHEMA public FROM {ROLE}")
