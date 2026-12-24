"""Pemetaan entitas ke respons API. Seluruh stempel waktu dikirim dalam UTC."""

from __future__ import annotations

from datetime import datetime, timezone

from app.domain.versioning import StockFreshnessError, validate_stock_freshness
from app.models.entities import Order, Slot, StockSnapshot
from app.schemas.contracts import OrderItem, OrderSlot, SlotResponse, StockItem


def as_utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc)


def stock_item(snapshot: StockSnapshot, now: datetime) -> StockItem:
    try:
        validate_stock_freshness(snapshot.measured_at, now)
        is_fresh = True
    except StockFreshnessError:
        is_fresh = False
    return StockItem(
        id=snapshot.id,
        store_id=snapshot.store_id,
        sku=snapshot.sku,
        available=snapshot.available,
        capacity=snapshot.capacity,
        daily_demand=snapshot.daily_demand,
        unit=snapshot.unit,
        measured_at=as_utc(snapshot.measured_at),
        revision=snapshot.revision,
        is_fresh=is_fresh,
    )


def slot_response(slot: Slot) -> SlotResponse:
    return SlotResponse(
        id=slot.id,
        distributor_id=slot.distributor_id,
        route_id=slot.route_id,
        service=slot.service,
        eta_date=slot.eta_date,
        cutoff_at=as_utc(slot.cutoff_at),
        cost_idr=slot.cost_idr,
        revision=slot.revision,
    )


def order_item(order: Order, slot: Slot) -> OrderItem:
    return OrderItem(
        id=order.id,
        store_id=order.store_id,
        sku=order.sku,
        qty=order.qty,
        unit=order.unit,
        status=order.status,
        revision=order.revision,
        opt_in=order.opt_in,
        earliest=order.earliest,
        latest=order.latest,
        slot=OrderSlot(
            id=slot.id,
            route_id=slot.route_id,
            service=slot.service,
            eta_date=slot.eta_date,
            cutoff_at=as_utc(slot.cutoff_at),
            cost_idr=slot.cost_idr,
            revision=slot.revision,
        ),
    )
