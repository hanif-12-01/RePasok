"""Endpoint stok toko: `GET /api/v1/stocks`, `POST /api/v1/stocks` (pemilik toko).

Stok baru juga menjawab `input_requests`, menandai usulan terdampak STALE, dan mengantrekan
analisis ulang (lihat `app/services/data_changes.py`).
"""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.api.deps import require_idempotency_key, store_read, store_write
from app.api.errors import ApiError, new_trace_id
from app.db import get_api_session
from app.models.entities import StockHead, StockSnapshot
from app.schemas.contracts import StockCreateRequest, StockItem, StockListResponse
from app.services.auth import SessionActor
from app.services.common import new_id, utc_now
from app.services.idempotency_store import run_idempotent
from app.services.data_changes import apply_stock_change
from app.services.views import stock_item

router = APIRouter()

# Toleransi selisih jam klien/container; waktu dalam rentang ini dipotong ke waktu server.
CLOCK_SKEW_TOLERANCE = timedelta(seconds=60)


@router.get("/stocks", response_model=StockListResponse, summary="Stok terkini toko sendiri")
def list_stocks(actor: SessionActor = Depends(store_read), db: Session = Depends(get_api_session)):
    snapshots = db.scalars(
        select(StockSnapshot)
        .join(StockHead, StockHead.current_snapshot_id == StockSnapshot.id)
        .where(StockHead.store_id == actor.store_id)
        .order_by(StockHead.sku)
    ).all()
    now = utc_now()
    return StockListResponse(items=[stock_item(snapshot, now) for snapshot in snapshots])


def _append_snapshot(db: Session, store_id: str, payload: StockCreateRequest, trace_id: str) -> StockItem:
    now = utc_now()
    measured_at = payload.measured_at
    if measured_at > now + CLOCK_SKEW_TOLERANCE:
        raise ApiError(422, "MEASURED_AT_IN_FUTURE", "Waktu pengukuran stok tidak boleh di masa depan.")
    measured_at = min(measured_at, now)

    # Pastikan baris induk ada, lalu kunci agar penulis stok toko+SKU yang sama antre.
    db.execute(
        insert(StockHead)
        .values(id=new_id("head"), store_id=store_id, sku=payload.sku, revision=1, updated_at=now)
        .on_conflict_do_nothing(index_elements=["store_id", "sku"])
    )
    head = db.scalars(
        select(StockHead)
        .where(StockHead.store_id == store_id, StockHead.sku == payload.sku)
        .with_for_update()
    ).one()
    revision = 1 if head.current_snapshot_id is None else head.revision + 1

    snapshot = StockSnapshot(
        id=new_id("snap"),
        store_id=store_id,
        sku=payload.sku,
        available=payload.available,
        capacity=payload.capacity,
        daily_demand=payload.daily_demand,
        unit=payload.unit,
        measured_at=measured_at,
        revision=revision,
        created_at=now,
    )
    db.add(snapshot)
    db.flush()
    head.current_snapshot_id = snapshot.id
    head.revision = revision
    head.updated_at = now
    db.flush()
    apply_stock_change(db, store_id, payload.sku, trace_id)
    return stock_item(snapshot, now)


@router.post("/stocks", status_code=201, response_model=StockItem, summary="Konfirmasi kondisi stok toko")
def create_stock_snapshot(
    payload: StockCreateRequest,
    request: Request,
    actor: SessionActor = Depends(store_write),
    idempotency_key: str = Depends(require_idempotency_key),
    db: Session = Depends(get_api_session),
):
    trace_id = getattr(request.state, "trace_id", None) or new_trace_id()
    return run_idempotent(
        db,
        actor_id=actor.user_id,
        operation="stocks.create",
        key=idempotency_key,
        payload=payload.model_dump(mode="json"),
        status_code=201,
        action=lambda: _append_snapshot(db, actor.store_id, payload, trace_id),
    )
