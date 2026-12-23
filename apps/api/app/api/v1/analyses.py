"""Endpoint analisis agen: `POST /analyses`, `GET /analyses/{id}`, `POST /analyses/{id}/cancel`."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import require_idempotency_key
from app.api.errors import not_implemented
from app.schemas.contracts import AnalysisCreateRequest, ErrorResponse

router = APIRouter()


@router.post(
    "/analyses",
    status_code=202,
    responses={501: {"model": ErrorResponse}},
    summary="Antrekan tugas analisis agen untuk sebuah pesanan (stub)",
)
def create_analysis(
    payload: AnalysisCreateRequest,
    idempotency_key: str = Depends(require_idempotency_key),
):
    _ = (payload, idempotency_key)
    return not_implemented("POST /api/v1/analyses")


@router.get(
    "/analyses/{job_id}",
    status_code=200,
    responses={501: {"model": ErrorResponse}},
    summary="Ambil status analisis (target polling web tiap 2 detik) (stub)",
)
def get_analysis_status(job_id: str):
    _ = job_id
    return not_implemented("GET /api/v1/analyses/{id}")


@router.post(
    "/analyses/{job_id}/cancel",
    status_code=200,
    responses={501: {"model": ErrorResponse}},
    summary="Hentikan analisis sebelum usulan terbit (stub)",
)
def cancel_analysis(
    job_id: str,
    idempotency_key: str = Depends(require_idempotency_key),
):
    _ = (job_id, idempotency_key)
    return not_implemented("POST /api/v1/analyses/{id}/cancel")
