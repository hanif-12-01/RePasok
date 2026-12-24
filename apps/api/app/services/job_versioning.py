"""Versi data pesanan jangkar untuk `agent_jobs.input_version`.

Berbeda dengan `domain.versioning.compute_input_version` (versi PASANGAN, disimpan per baris di
`simulation_runs.input_version`): di sini hanya data milik pesanan jangkar, karena pasangan belum
diketahui saat tugas diantrekan.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Order, Slot, StockHead
from app.services.idempotency import hash_request_payload


def compute_order_input_version(
    db: Session,
    order: Order,
    slot: Slot,
    local_base_date: date,
    policy_version: str,
) -> str:
    snapshot_id = db.scalar(
        select(StockHead.current_snapshot_id).where(
            StockHead.store_id == order.store_id, StockHead.sku == order.sku
        )
    )
    digest = hash_request_payload(
        {
            "order_id": order.id,
            "order_revision": order.revision,
            "slot_id": slot.id,
            "slot_revision": slot.revision,
            "snapshot_id": snapshot_id,
            "local_base_date": local_base_date.isoformat(),
            "policy_version": policy_version,
        }
    )
    return f"o1:{digest}"
