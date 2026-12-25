"""Tanda hidup pekerja untuk pemeriksaan kesiapan.

Revision ID: 0003_worker_status
Revises: 0002_worker_grants
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0003_worker_status"
down_revision = "0002_worker_grants"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "worker_status",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("model_mode", sa.String(16), nullable=False),
        sa.Column("seen_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.execute("GRANT SELECT, INSERT, UPDATE (model_mode, seen_at) ON worker_status TO repasok_worker")


def downgrade() -> None:
    op.drop_table("worker_status")
