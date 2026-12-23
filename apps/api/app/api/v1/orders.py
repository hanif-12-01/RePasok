"""Endpoint pesanan: `POST /orders`, `PATCH /orders/{id}`, `GET /orders`."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import require_idempotency_key
from app.api.errors import not_implemented
from app.schemas.contracts import ErrorResponse, OrderCreateRequest, OrderPatchRequest

router = APIRouter()


@router.post(
    "/orders",
    status_code=201,
    responses={501: {"model": ErrorResponse}},
    summary="Buat pesanan tervalidasi pada slot tertentu (stub)",
)
def create_order(
    payload: OrderCreateRequest,
    idempotency_key: str = Depends(require_idempotency_key),
):
    _ = (payload, idempotency_key)
    return not_implemented("POST /api/v1/orders")


@router.patch(
    "/orders/{order_id}",
    status_code=200,
    responses={501: {"model": ErrorResponse}},
    summary="Perbarui opt_in (toko) atau status label (distributor) (stub)",
)
def patch_order(
    order_id: str,
    payload: OrderPatchRequest,
    idempotency_key: str = Depends(require_idempotency_key),
):
    _ = (order_id, payload, idempotency_key)
    return not_implemented("PATCH /api/v1/orders/{id}")


@router.get(
    "/orders",
    status_code=200,
    responses={501: {"model": ErrorResponse}},
    summary="Daftar pesanan sesuai lingkup peran sesi (stub)",
)
def list_orders():
    return not_implemented("GET /api/v1/orders")
