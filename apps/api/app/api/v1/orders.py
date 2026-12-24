"""Endpoint pesanan: `POST /orders`, `PATCH /orders/{id}`, `GET /orders`.

Lingkup objek: toko hanya pesanan tokonya; distributor hanya pesanan pada slot miliknya.
Objek di luar lingkup dijawab 404. Perubahan lewat PATCH membuat usulan terbuka yang memuat
pesanan itu menjadi STALE.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import Select, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import (
    distributor_write,
    require_csrf,
    require_idempotency_key,
    require_session_actor,
)
from app.api.errors import ApiError, new_trace_id, not_found
from app.db import get_api_session
from app.models.entities import Membership, Order, Slot
from app.schemas.contracts import (
    OrderCreateRequest,
    OrderItem,
    OrderListResponse,
    OrderPatchRequest,
)
from app.services.auth import SessionActor
from app.services.common import new_id
from app.services.data_changes import apply_order_change
from app.services.idempotency_store import run_idempotent
from app.services.views import order_item

router = APIRouter()


def _scoped_orders(actor: SessionActor) -> Select:
    query = (
        select(Order, Slot)
        .join(Slot, Order.slot_id == Slot.id)
        .where(Slot.distributor_id == actor.distributor_id)
    )
    if actor.role == "STORE":
        query = query.where(Order.store_id == actor.store_id)
    return query


def _create(db: Session, actor: SessionActor, payload: OrderCreateRequest) -> OrderItem:
    if payload.earliest > payload.latest:
        raise ApiError(422, "INVALID_WINDOW", "Tanggal terawal tidak boleh melewati tanggal terakhir.")
    store_in_scope = db.scalar(
        select(Membership.id)
        .where(
            Membership.role == "STORE",
            Membership.store_id == payload.store_id,
            Membership.distributor_id == actor.distributor_id,
        )
        .limit(1)
    )
    slot = db.get(Slot, payload.slot_id)
    if store_in_scope is None or slot is None or slot.distributor_id != actor.distributor_id:
        raise not_found()
    if not payload.earliest <= slot.eta_date <= payload.latest:
        raise ApiError(
            422, "ETA_OUTSIDE_WINDOW", "Tanggal tiba slot berada di luar rentang penerimaan toko."
        )

    order = Order(
        id=new_id("order"),
        status="ALLOCATED",
        revision=1,
        opt_in=False,
        **payload.model_dump(),
    )
    try:
        with db.begin_nested():
            db.add(order)
    except IntegrityError as exc:
        if "uq_orders_slot_id" not in str(exc.orig):
            raise
        raise ApiError(409, "SLOT_TAKEN", "Slot sudah dipakai pesanan lain.") from None
    return order_item(order, slot)


@router.post("/orders", status_code=201, response_model=OrderItem, summary="Buat pesanan pada slot tertentu")
def create_order(
    payload: OrderCreateRequest,
    actor: SessionActor = Depends(distributor_write),
    idempotency_key: str = Depends(require_idempotency_key),
    db: Session = Depends(get_api_session),
):
    return run_idempotent(
        db,
        actor_id=actor.user_id,
        operation="orders.create",
        key=idempotency_key,
        payload=payload.model_dump(mode="json"),
        status_code=201,
        action=lambda: _create(db, actor, payload),
    )


def _patch(
    db: Session, actor: SessionActor, order_id: str, payload: OrderPatchRequest, trace_id: str
) -> OrderItem:
    row = db.execute(
        _scoped_orders(actor).where(Order.id == order_id).with_for_update(of=Order)
    ).first()
    if row is None:
        raise not_found()
    order, slot = row

    if actor.role == "STORE":
        if payload.label_status is not None:
            raise ApiError(403, "FORBIDDEN", "Toko hanya boleh mengubah opt_in.")
        column, value = "opt_in", payload.opt_in
    else:
        if payload.opt_in is not None:
            raise ApiError(403, "FORBIDDEN", "Distributor hanya boleh mengubah status label.")
        column, value = "status", payload.label_status
    if value is None:
        raise ApiError(422, "VALIDATION_ERROR", "Tidak ada perubahan yang dikirim.")
    if order.revision != payload.expected_revision:
        raise ApiError(409, "VERSION_CONFLICT", "Pesanan sudah berubah. Muat ulang data terbaru.")

    # Revisi hanya naik bila nilai benar-benar berubah, agar versi data tidak berganti sia-sia.
    if getattr(order, column) != value:
        setattr(order, column, value)
        order.revision += 1
        db.flush()
        apply_order_change(db, order.id, trace_id)
    return order_item(order, slot)


@router.patch(
    "/orders/{order_id}",
    response_model=OrderItem,
    summary="Perbarui opt_in (toko) atau status label (distributor)",
)
def patch_order(
    order_id: str,
    payload: OrderPatchRequest,
    request: Request,
    actor: SessionActor = Depends(require_csrf),
    idempotency_key: str = Depends(require_idempotency_key),
    db: Session = Depends(get_api_session),
):
    trace_id = getattr(request.state, "trace_id", None) or new_trace_id()
    return run_idempotent(
        db,
        actor_id=actor.user_id,
        operation="orders.patch",
        key=idempotency_key,
        payload={"order_id": order_id, **payload.model_dump(mode="json")},
        status_code=200,
        action=lambda: _patch(db, actor, order_id, payload, trace_id),
    )


@router.get("/orders", response_model=OrderListResponse, summary="Daftar pesanan sesuai lingkup peran")
def list_orders(actor: SessionActor = Depends(require_session_actor), db: Session = Depends(get_api_session)):
    rows = db.execute(_scoped_orders(actor).order_by(Slot.eta_date, Order.id)).all()
    return OrderListResponse(items=[order_item(order, slot) for order, slot in rows])
