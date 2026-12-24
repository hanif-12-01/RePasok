"""Endpoint daftar toko: `GET /api/v1/stores` (distributor)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import distributor_read
from app.db import get_api_session
from app.models.entities import Membership
from app.schemas.contracts import StoreItem, StoreListResponse
from app.services.auth import SessionActor

router = APIRouter()


@router.get("/stores", response_model=StoreListResponse, summary="Daftar toko dalam lingkup distributor")
def list_stores(actor: SessionActor = Depends(distributor_read), db: Session = Depends(get_api_session)):
    store_ids = db.scalars(
        select(Membership.store_id)
        .where(Membership.role == "STORE", Membership.distributor_id == actor.distributor_id)
        .distinct()
        .order_by(Membership.store_id)
    ).all()
    return StoreListResponse(items=[StoreItem(store_id=store_id) for store_id in store_ids])
