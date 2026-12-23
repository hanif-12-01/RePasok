"""Endpoint usulan & persetujuan tiga pihak."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import require_idempotency_key
from app.api.errors import not_implemented
from app.schemas.contracts import (
    ErrorResponse,
    ProposalCommitRequest,
    ProposalDecisionRequest,
)

router = APIRouter()


@router.get(
    "/proposals/{proposal_id}",
    status_code=200,
    responses={501: {"model": ErrorResponse}},
    summary="Detail usulan tersaring sesuai pihak terkait (stub)",
)
def get_proposal(proposal_id: str):
    _ = proposal_id
    return not_implemented("GET /api/v1/proposals/{id}")


@router.post(
    "/proposals/{proposal_id}/publish",
    status_code=200,
    responses={501: {"model": ErrorResponse}},
    summary="Terbitkan draf, tahan dua pesanan, dan undang kedua toko (stub)",
)
def publish_proposal(
    proposal_id: str,
    idempotency_key: str = Depends(require_idempotency_key),
):
    _ = (proposal_id, idempotency_key)
    return not_implemented("POST /api/v1/proposals/{id}/publish")


@router.post(
    "/proposals/{proposal_id}/decisions",
    status_code=200,
    responses={501: {"model": ErrorResponse}},
    summary="Keputusan APPROVE/REJECT dari toko yang diundang (stub)",
)
def submit_decision(
    proposal_id: str,
    payload: ProposalDecisionRequest,
    idempotency_key: str = Depends(require_idempotency_key),
):
    _ = (proposal_id, payload, idempotency_key)
    return not_implemented("POST /api/v1/proposals/{id}/decisions")


@router.post(
    "/proposals/{proposal_id}/commit",
    status_code=200,
    responses={501: {"model": ErrorResponse}},
    summary="Pengesahan distributor dan penukaran dua slot atomik (stub)",
)
def commit_proposal(
    proposal_id: str,
    payload: ProposalCommitRequest,
    idempotency_key: str = Depends(require_idempotency_key),
):
    _ = (proposal_id, payload, idempotency_key)
    return not_implemented("POST /api/v1/proposals/{id}/commit")


@router.get(
    "/proposals/{proposal_id}/history",
    status_code=200,
    responses={501: {"model": ErrorResponse}},
    summary="Riwayat peristiwa sesuai hak akses pemanggil (stub)",
)
def get_proposal_history(proposal_id: str):
    _ = proposal_id
    return not_implemented("GET /api/v1/proposals/{id}/history")
