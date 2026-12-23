"""Endpoint stok toko: `POST /api/v1/stocks` (pemilik toko)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import require_idempotency_key
from app.api.errors import not_implemented
from app.schemas.contracts import ErrorResponse, StockCreateRequest

router = APIRouter()


@router.post(
    "/stocks",
    status_code=201,
    responses={501: {"model": ErrorResponse}},
    summary="Konfirmasi kondisi stok toko (stub)",
)
def create_stock_snapshot(
    payload: StockCreateRequest,
    idempotency_key: str = Depends(require_idempotency_key),
):
    # TODO: Cek sesi pemilik toko, simpan stock_snapshot + update stock_heads,
    # tandai usulan terdampak STALE, lalu antrekan analisis baru.
    _ = (payload, idempotency_key)
    return not_implemented("POST /api/v1/stocks")
