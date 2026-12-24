"""Endpoint slot pengiriman: `GET` dan `POST /api/v1/slots` (distributor)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import distributor_read, distributor_write, require_idempotency_key
from app.db import get_api_session
from app.models.entities import Order, Slot
from app.schemas.contracts import (
    SlotCreateRequest,
    SlotListItem,
    SlotListResponse,
    SlotResponse,
)
from app.services.auth import SessionActor
from app.services.common import new_id
from app.services.idempotency_store import run_idempotent
from app.services.views import slot_response

router = APIRouter()


@router.get("/slots", response_model=SlotListResponse, summary="Daftar slot milik distributor")
def list_slots(actor: SessionActor = Depends(distributor_read), db: Session = Depends(get_api_session)):
    rows = db.execute(
        select(Slot, Order.id)
        .outerjoin(Order, Order.slot_id == Slot.id)
        .where(Slot.distributor_id == actor.distributor_id)
        .order_by(Slot.eta_date, Slot.id)
    ).all()
    return SlotListResponse(
        items=[SlotListItem(**slot_response(slot).model_dump(), order_id=order_id) for slot, order_id in rows]
    )


@router.post("/slots", status_code=201, response_model=SlotResponse, summary="Buat alokasi pengiriman baru")
def create_slot(
    payload: SlotCreateRequest,
    actor: SessionActor = Depends(distributor_write),
    idempotency_key: str = Depends(require_idempotency_key),
    db: Session = Depends(get_api_session),
):
    def action() -> SlotResponse:
        slot = Slot(
            id=new_id("slot"),
            distributor_id=actor.distributor_id,
            revision=1,
            **payload.model_dump(),
        )
        db.add(slot)
        db.flush()
        return slot_response(slot)

    return run_idempotent(
        db,
        actor_id=actor.user_id,
        operation="slots.create",
        key=idempotency_key,
        payload=payload.model_dump(mode="json"),
        status_code=201,
        action=action,
    )
