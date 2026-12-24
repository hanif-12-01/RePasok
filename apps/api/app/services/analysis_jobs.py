"""Antrean tugas analisis (`agent_jobs`) dari sisi API."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.entities import AgentJob, Order, Slot
from app.services.common import local_date, new_id, utc_now
from app.services.job_versioning import compute_order_input_version

# Harus sama dengan predikat indeks parsial `uq_agent_jobs_active_goal_version`.
ACTIVE_STATUSES = ("QUEUED", "RUNNING", "WAITING_INPUT")


def enqueue_analysis(db: Session, order: Order, slot: Slot, goal: str, trace_id: str) -> AgentJob:
    """Antrekan tugas untuk data pesanan terkini. Pemanggil yang commit.

    Bila sudah ada tugas aktif identik (pesanan, tujuan, versi data), tugas itu dikembalikan.
    """
    settings = get_settings()
    now = utc_now()
    input_version = compute_order_input_version(
        db, order, slot, local_date(now, settings.default_timezone), settings.policy_version
    )
    job = AgentJob(
        id=new_id("job"),
        order_id=order.id,
        goal=goal,
        input_version=input_version,
        status="QUEUED",
        attempts=0,
        trace_id=trace_id,
        created_at=now,
    )
    try:
        with db.begin_nested():
            db.add(job)
    except IntegrityError:
        existing = db.scalars(
            select(AgentJob).where(
                AgentJob.order_id == order.id,
                AgentJob.goal == goal,
                AgentJob.input_version == input_version,
                AgentJob.status.in_(ACTIVE_STATUSES),
            )
        ).first()
        if existing is None:  # galat integritas lain, bukan duplikat tugas aktif
            raise
        return existing
    return job
