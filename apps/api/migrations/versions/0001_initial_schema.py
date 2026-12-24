"""Skema awal RePasok (sebelumnya TukarGiliran).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-23

Mengacu pada Draf Teknis 0.1 hlm. 7 dan 9. Disunting langsung (bukan revisi 0002) karena
belum pernah diterapkan ke database mana pun. Harus selaras dengan `app/models/entities.py`.

TODO:
- Tinjau kembali isolasi data per sesi penguji demo dan konversi satuan SKU.
- Pastikan role PostgreSQL `repasok_worker` dan grants least-privilege diterapkan
  melalui skrip provisi terpisah (lihat `infra/postgres/init/00-roles-notes.sql`).
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("username", sa.String(64), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("username", name="uq_users_username"),
    )

    op.create_table(
        "sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(64), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("csrf_token", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])

    op.create_table(
        "memberships",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(64), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("distributor_id", sa.String(64), nullable=False),
        sa.Column("store_id", sa.String(64), nullable=True),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('DISTRIBUTOR', 'STORE')", name="valid_role"),
        sa.UniqueConstraint(
            "user_id",
            "distributor_id",
            "store_id",
            name="uq_membership_scope",
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_index("ix_memberships_user_id", "memberships", ["user_id"])
    op.create_index("ix_memberships_distributor_id", "memberships", ["distributor_id"])
    op.create_index("ix_memberships_store_id", "memberships", ["store_id"])

    op.create_table(
        "stock_heads",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("sku", sa.String(64), nullable=False),
        sa.Column("current_snapshot_id", sa.String(64), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("revision >= 1", name="positive_revision"),
        sa.UniqueConstraint("store_id", "sku", name="uq_stock_heads_store_sku"),
    )

    op.create_table(
        "stock_snapshots",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("sku", sa.String(64), nullable=False),
        sa.Column("available", sa.Integer(), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("daily_demand", sa.Integer(), nullable=False),
        sa.Column("unit", sa.String(32), nullable=False),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("available >= 0", name="non_negative_available"),
        sa.CheckConstraint("daily_demand >= 0", name="non_negative_demand"),
        sa.CheckConstraint("capacity > 0", name="positive_capacity"),
        sa.UniqueConstraint("store_id", "sku", "revision", name="uq_stock_snapshot_rev"),
    )
    op.create_index("ix_stock_snapshots_store_id", "stock_snapshots", ["store_id"])
    op.create_index("ix_stock_snapshots_sku", "stock_snapshots", ["sku"])

    op.create_foreign_key(
        "fk_stock_heads_current_snapshot",
        "stock_heads",
        "stock_snapshots",
        ["current_snapshot_id"],
        ["id"],
    )

    op.create_table(
        "slots",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("distributor_id", sa.String(64), nullable=False),
        sa.Column("route_id", sa.String(64), nullable=False),
        sa.Column("service", sa.String(64), nullable=False),
        sa.Column("eta_date", sa.Date(), nullable=False),
        sa.Column("cutoff_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cost_idr", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.CheckConstraint("cost_idr >= 0", name="non_negative_cost_idr"),
        sa.CheckConstraint("revision >= 1", name="positive_revision"),
    )
    op.create_index("ix_slots_distributor_id", "slots", ["distributor_id"])
    op.create_index("ix_slots_route_id", "slots", ["route_id"])

    op.create_table(
        "orders",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("sku", sa.String(64), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("unit", sa.String(32), nullable=False),
        sa.Column("slot_id", sa.String(64), sa.ForeignKey("slots.id"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("opt_in", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("earliest", sa.Date(), nullable=False),
        sa.Column("latest", sa.Date(), nullable=False),
        # DEFERRABLE agar dua slot dapat ditukar dalam satu transaksi.
        sa.UniqueConstraint("slot_id", name="uq_orders_slot_id", deferrable=True, initially="IMMEDIATE"),
        sa.CheckConstraint("qty > 0", name="positive_qty"),
        sa.CheckConstraint("earliest <= latest", name="valid_window"),
        sa.CheckConstraint("revision >= 1", name="positive_revision"),
    )
    op.create_index("ix_orders_store_id", "orders", ["store_id"])
    op.create_index("ix_orders_sku", "orders", ["sku"])

    op.create_table(
        "agent_jobs",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("order_id", sa.String(64), sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("goal", sa.String(128), nullable=False),
        sa.Column("input_version", sa.String(128), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("trace_id", sa.String(64), nullable=False),
        sa.Column("proposal_id", sa.String(64), nullable=True),
        sa.Column("result_code", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "uq_agent_jobs_active_goal_version",
        "agent_jobs",
        ["order_id", "goal", "input_version"],
        unique=True,
        postgresql_where=sa.text("status IN ('QUEUED', 'RUNNING', 'WAITING_INPUT')"),
    )

    op.create_table(
        "agent_events",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("job_id", sa.String(64), sa.ForeignKey("agent_jobs.id"), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("stage", sa.String(64), nullable=False),
        sa.Column("input_version", sa.String(128), nullable=False),
        sa.Column("tool", sa.String(64), nullable=False),
        sa.Column("result_code", sa.String(64), nullable=False),
        sa.Column("payload_redacted", postgresql.JSONB(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("job_id", "seq", name="uq_agent_events_job_seq"),
    )

    op.create_table(
        "simulation_runs",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("job_id", sa.String(64), sa.ForeignKey("agent_jobs.id"), nullable=False),
        sa.Column("pair_ids", postgresql.JSONB(), nullable=False),
        sa.Column("snapshot_ids", postgresql.JSONB(), nullable=False),
        sa.Column("slot_versions", postgresql.JSONB(), nullable=False),
        sa.Column("policy_version", sa.String(32), nullable=False),
        sa.Column("input_version", sa.String(128), nullable=False),
        sa.Column("metrics", postgresql.JSONB(), nullable=False),
        sa.Column("swap_class", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("swap_class IN ('PASS', 'FRAGILE', 'FAIL')", name="valid_swap_class"),
    )

    op.create_table(
        "proposals",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("run_id", sa.String(64), sa.ForeignKey("simulation_runs.id"), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(32), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "state IN ('DRAFT', 'PENDING', 'READY', 'COMMITTED', 'REJECTED', 'EXPIRED', 'STALE')",
            name="valid_proposal_state",
        ),
        sa.CheckConstraint("revision >= 1", name="positive_revision"),
    )

    op.create_table(
        "holds",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("order_id", sa.String(64), sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("proposal_id", sa.String(64), sa.ForeignKey("proposals.id"), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "uq_holds_one_active_per_order",
        "holds",
        ["order_id"],
        unique=True,
        postgresql_where=sa.text("active = true"),
    )

    op.create_table(
        "decisions",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("proposal_id", sa.String(64), sa.ForeignKey("proposals.id"), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("party_id", sa.String(64), nullable=False),
        sa.Column("choice", sa.String(16), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_id", sa.String(64), nullable=False),
        sa.CheckConstraint("choice IN ('APPROVE', 'REJECT')", name="valid_decision_choice"),
        sa.UniqueConstraint("proposal_id", "revision", "party_id", name="uq_decision_per_party_rev"),
    )

    op.create_table(
        "input_requests",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("job_id", sa.String(64), sa.ForeignKey("agent_jobs.id"), nullable=False),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("field", sa.String(64), nullable=False),
        sa.Column("reason_code", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_input_requests_job_id", "input_requests", ["job_id"])
    op.create_index("ix_input_requests_store_id", "input_requests", ["store_id"])

    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("trace_id", sa.String(64), nullable=False),
        sa.Column("actor_id", sa.String(64), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("subject", sa.String(128), nullable=False),
        sa.Column("before", postgresql.JSONB(), nullable=True),
        sa.Column("after", postgresql.JSONB(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_events_trace_id", "audit_events", ["trace_id"])

    op.create_table(
        "requests",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("actor_id", sa.String(64), nullable=False),
        sa.Column("operation", sa.String(64), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("response_body", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("actor_id", "operation", "idempotency_key", name="uq_request_idempotency"),
    )


def downgrade() -> None:
    # DROP TABLE ikut menghapus indeks dan constraint milik tabel tersebut.
    op.drop_table("requests")
    op.drop_table("audit_events")
    op.drop_table("input_requests")
    op.drop_table("decisions")
    op.drop_table("holds")
    op.drop_table("proposals")
    op.drop_table("simulation_runs")
    op.drop_table("agent_events")
    op.drop_table("agent_jobs")
    op.drop_table("orders")
    op.drop_table("slots")
    op.drop_constraint("fk_stock_heads_current_snapshot", "stock_heads", type_="foreignkey")
    op.drop_table("stock_snapshots")
    op.drop_table("stock_heads")
    op.drop_table("memberships")
    op.drop_table("sessions")
    op.drop_table("users")
