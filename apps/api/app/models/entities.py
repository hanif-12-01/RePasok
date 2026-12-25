"""Entitas SQLAlchemy berdasarkan Draf Teknis 0.1 hlm. 7.

Harus selaras dengan `migrations/versions/0001_initial_schema.py`; kesamaannya diperiksa di
`tests/unit/test_api_schema.py` (DDL offline) dan `tests/integration` (PostgreSQL nyata).

TODO sebelum rilis:
- Verifikasi isolasi data per sesi penguji demo (apakah tambah `sandbox_session_id`).
- Verifikasi tabel konversi satuan SKU (`unit_conversions`) jika dibutuhkan.
- Verifikasi strategi retensi `audit_events` dan `requests`.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    username: Mapped[str] = mapped_column(String(64), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (UniqueConstraint("username", name="uq_users_username"),)


class AuthSession(Base):
    """Sesi login. Hanya hash token yang disimpan; token asli hanya ada di cookie."""

    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id"), nullable=False, index=True)
    csrf_token: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Membership(Base):
    __tablename__ = "memberships"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id"), nullable=False, index=True)
    distributor_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    store_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("role IN ('DISTRIBUTOR', 'STORE')", name="valid_role"),
        # NULLS NOT DISTINCT: distributor (store_id NULL) tidak boleh terdaftar ganda.
        UniqueConstraint(
            "user_id",
            "distributor_id",
            "store_id",
            name="uq_membership_scope",
            postgresql_nulls_not_distinct=True,
        ),
    )


class StockHead(Base):
    __tablename__ = "stock_heads"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    store_id: Mapped[str] = mapped_column(String(64), nullable=False)
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    current_snapshot_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("stock_snapshots.id", use_alter=True, name="fk_stock_heads_current_snapshot"),
        nullable=True,
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("store_id", "sku", name="uq_stock_heads_store_sku"),
        CheckConstraint("revision >= 1", name="positive_revision"),
    )


class StockSnapshot(Base):
    __tablename__ = "stock_snapshots"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    store_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    sku: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    available: Mapped[int] = mapped_column(Integer, nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    daily_demand: Mapped[int] = mapped_column(Integer, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("available >= 0", name="non_negative_available"),
        CheckConstraint("daily_demand >= 0", name="non_negative_demand"),
        CheckConstraint("capacity > 0", name="positive_capacity"),
        UniqueConstraint("store_id", "sku", "revision", name="uq_stock_snapshot_rev"),
    )


class Slot(Base):
    __tablename__ = "slots"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    distributor_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    route_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    service: Mapped[str] = mapped_column(String(64), nullable=False)
    eta_date: Mapped[date] = mapped_column(Date, nullable=False)
    cutoff_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    cost_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    __table_args__ = (
        CheckConstraint("cost_idr >= 0", name="non_negative_cost_idr"),
        CheckConstraint("revision >= 1", name="positive_revision"),
    )


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    store_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    sku: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    slot_id: Mapped[str] = mapped_column(String(64), ForeignKey("slots.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    opt_in: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    earliest: Mapped[date] = mapped_column(Date, nullable=False)
    latest: Mapped[date] = mapped_column(Date, nullable=False)

    __table_args__ = (
        # DEFERRABLE agar dua slot dapat ditukar dalam satu transaksi (SET CONSTRAINTS ... DEFERRED).
        UniqueConstraint("slot_id", name="uq_orders_slot_id", deferrable=True, initially="IMMEDIATE"),
        CheckConstraint("qty > 0", name="positive_qty"),
        CheckConstraint("earliest <= latest", name="valid_window"),
        CheckConstraint("revision >= 1", name="positive_revision"),
    )


class AgentJob(Base):
    __tablename__ = "agent_jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(String(64), ForeignKey("orders.id"), nullable=False)
    goal: Mapped[str] = mapped_column(String(128), nullable=False)
    # Versi data pesanan jangkar saja (lihat app/services/job_versioning.py).
    # Versi pasangan disimpan per baris di simulation_runs.input_version.
    input_version: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False)
    proposal_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    result_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index(
            "uq_agent_jobs_active_goal_version",
            "order_id",
            "goal",
            "input_version",
            unique=True,
            postgresql_where=text("status IN ('QUEUED', 'RUNNING', 'WAITING_INPUT')"),
        ),
    )


class AgentEvent(Base):
    __tablename__ = "agent_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(String(64), ForeignKey("agent_jobs.id"), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    stage: Mapped[str] = mapped_column(String(64), nullable=False)
    input_version: Mapped[str] = mapped_column(String(128), nullable=False)
    tool: Mapped[str] = mapped_column(String(64), nullable=False)
    result_code: Mapped[str] = mapped_column(String(64), nullable=False)
    # Hanya hasil tersaring; jangan simpan pesan mentah atau penalaran internal model.
    payload_redacted: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (UniqueConstraint("job_id", "seq", name="uq_agent_events_job_seq"),)


class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(String(64), ForeignKey("agent_jobs.id"), nullable=False)
    pair_ids: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    snapshot_ids: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    slot_versions: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    # Hasil domain.versioning.compute_input_version untuk pasangan yang disimulasikan.
    input_version: Mapped[str] = mapped_column(String(128), nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    swap_class: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("swap_class IN ('PASS', 'FRAGILE', 'FAIL')", name="valid_swap_class"),
    )


class Proposal(Base):
    __tablename__ = "proposals"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), ForeignKey("simulation_runs.id"), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    state: Mapped[str] = mapped_column(String(32), nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "state IN ('DRAFT', 'PENDING', 'READY', 'COMMITTED', 'REJECTED', 'EXPIRED', 'STALE')",
            name="valid_proposal_state",
        ),
        CheckConstraint("revision >= 1", name="positive_revision"),
    )


class Hold(Base):
    __tablename__ = "holds"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(String(64), ForeignKey("orders.id"), nullable=False)
    proposal_id: Mapped[str] = mapped_column(String(64), ForeignKey("proposals.id"), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index(
            "uq_holds_one_active_per_order",
            "order_id",
            unique=True,
            postgresql_where=text("active = true"),
        ),
    )


class Decision(Base):
    __tablename__ = "decisions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    proposal_id: Mapped[str] = mapped_column(String(64), ForeignKey("proposals.id"), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    party_id: Mapped[str] = mapped_column(String(64), nullable=False)
    choice: Mapped[str] = mapped_column(String(16), nullable=False)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)

    __table_args__ = (
        CheckConstraint("choice IN ('APPROVE', 'REJECT')", name="valid_decision_choice"),
        UniqueConstraint("proposal_id", "revision", "party_id", name="uq_decision_per_party_rev"),
    )


class InputRequest(Base):
    """Pertanyaan data yang dibuat alat `request_input` saat tugas berstatus WAITING_INPUT."""

    __tablename__ = "input_requests"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(String(64), ForeignKey("agent_jobs.id"), nullable=False, index=True)
    store_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    field: Mapped[str] = mapped_column(String(64), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    subject: Mapped[str] = mapped_column(String(128), nullable=False)
    before: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    after: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class IdempotencyRequest(Base):
    __tablename__ = "requests"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("actor_id", "operation", "idempotency_key", name="uq_request_idempotency"),
    )


class WorkerStatus(Base):
    """Tanda hidup pekerja; satu baris yang diperbarui berkala."""

    __tablename__ = "worker_status"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    model_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
