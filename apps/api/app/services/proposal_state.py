"""Perubahan status usulan yang dipakai bersama: penahanan, audit, dan kedaluwarsa.

Dipisah dari `proposal_workflow` karena `data_changes` juga membutuhkannya.
Kedaluwarsa diperiksa saat usulan diakses (tidak ada proses berkala); pekerja mengabaikan
penahanan yang sudah lewat waktu walau statusnya belum sempat diperbarui.
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.entities import AuditEvent, Hold, Proposal
from app.services.common import new_id, utc_now

# Hanya status yang sudah punya batas waktu dan masih bisa berubah.
EXPIRABLE_STATES = ("PENDING", "READY")
SYSTEM_ACTOR = "system"


def record_audit(
    db: Session,
    *,
    trace_id: str,
    actor_id: str,
    action: str,
    proposal_id: str,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> None:
    db.add(
        AuditEvent(
            id=new_id("audit"),
            trace_id=trace_id,
            actor_id=actor_id,
            action=action,
            subject=proposal_id,
            before=before,
            after=after,
            occurred_at=utc_now(),
        )
    )


def release_holds(db: Session, proposal_ids: Collection[str]) -> None:
    if not proposal_ids:
        return
    db.execute(
        update(Hold)
        .where(Hold.proposal_id.in_(proposal_ids), Hold.active.is_(True))
        .values(active=False, released_at=utc_now())
    )


def expire_due(db: Session, proposal_ids: Collection[str], trace_id: str) -> set[str]:
    """Tandai EXPIRED usulan yang batas waktunya lewat. Pemanggil yang commit."""
    if not proposal_ids:
        return set()
    expired = set(
        db.scalars(
            update(Proposal)
            .where(
                Proposal.id.in_(proposal_ids),
                Proposal.state.in_(EXPIRABLE_STATES),
                Proposal.expires_at <= utc_now(),
            )
            .values(state="EXPIRED")
            .returning(Proposal.id)
        )
    )
    release_holds(db, expired)
    for proposal_id in sorted(expired):
        record_audit(
            db,
            trace_id=trace_id,
            actor_id=SYSTEM_ACTOR,
            action="PROPOSAL_EXPIRED",
            proposal_id=proposal_id,
        )
    return expired


def active_hold_owners(db: Session, order_ids: Collection[str]) -> set[str]:
    return set(
        db.scalars(
            select(Hold.proposal_id).where(Hold.order_id.in_(order_ids), Hold.active.is_(True))
        )
    )
