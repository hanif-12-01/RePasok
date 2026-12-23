"""Endpoint slot pengiriman: `POST /api/v1/slots` (distributor)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import require_idempotency_key
from app.api.errors import not_implemented
from app.schemas.contracts import ErrorResponse, SlotCreateRequest

router = APIRouter()


@router.post(
    "/slots",
    status_code=201,
    responses={501: {"model": ErrorResponse}},
    summary="Buat alokasi pengiriman baru (stub)",
)
def create_slot(
    payload: SlotCreateRequest,
    idempotency_key: str = Depends(require_idempotency_key),
):
    # TODO: Cek sesi distributor, validasi biaya rupiah bulat & zona waktu, simpan slot.
    _ = (payload, idempotency_key)
    return not_implemented("POST /api/v1/slots")
