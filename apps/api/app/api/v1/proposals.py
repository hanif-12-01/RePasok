"""Endpoint usulan & persetujuan tiga pihak. Aturannya ada di `services/proposal_workflow`."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import (
    distributor_write,
    require_idempotency_key,
    require_session_actor,
    store_write,
)
from app.api.errors import new_trace_id
from app.db import get_api_session
from app.schemas.contracts import (
    ProposalCommitRequest,
    ProposalCommitResponse,
    ProposalDecisionRequest,
    ProposalDecisionResponse,
    ProposalHistoryResponse,
    ProposalListResponse,
    ProposalPublishRequest,
    ProposalSummaryResponse,
)
from app.services import proposal_workflow
from app.services.auth import SessionActor
from app.services.idempotency_store import run_idempotent

router = APIRouter()


def _trace_id(request: Request) -> str:
    return getattr(request.state, "trace_id", None) or new_trace_id()


@router.get(
    "/proposals",
    response_model=ProposalListResponse,
    summary="Usulan terbaru sesuai pihak terkait",
)
def list_proposals(
    request: Request,
    actor: SessionActor = Depends(require_session_actor),
    db: Session = Depends(get_api_session),
):
    return proposal_workflow.list_proposals(db, actor, _trace_id(request))


@router.get(
    "/proposals/{proposal_id}",
    response_model=ProposalSummaryResponse,
    summary="Detail usulan tersaring sesuai pihak terkait",
)
def get_proposal(
    proposal_id: str,
    request: Request,
    actor: SessionActor = Depends(require_session_actor),
    db: Session = Depends(get_api_session),
):
    return proposal_workflow.get_proposal(db, actor, proposal_id, _trace_id(request))


@router.post(
    "/proposals/{proposal_id}/publish",
    response_model=ProposalSummaryResponse,
    summary="Terbitkan draf, tahan dua pesanan, dan undang kedua toko",
)
def publish_proposal(
    proposal_id: str,
    payload: ProposalPublishRequest,
    request: Request,
    actor: SessionActor = Depends(distributor_write),
    idempotency_key: str = Depends(require_idempotency_key),
    db: Session = Depends(get_api_session),
):
    return run_idempotent(
        db,
        actor_id=actor.user_id,
        operation="proposals.publish",
        key=idempotency_key,
        payload={"proposal_id": proposal_id, **payload.model_dump()},
        status_code=200,
        action=lambda: proposal_workflow.publish_proposal(
            db, actor, proposal_id, payload.revision, _trace_id(request)
        ),
    )


@router.post(
    "/proposals/{proposal_id}/decisions",
    response_model=ProposalDecisionResponse,
    summary="Keputusan APPROVE/REJECT dari toko yang diundang",
)
def submit_decision(
    proposal_id: str,
    payload: ProposalDecisionRequest,
    request: Request,
    actor: SessionActor = Depends(store_write),
    idempotency_key: str = Depends(require_idempotency_key),
    db: Session = Depends(get_api_session),
):
    return run_idempotent(
        db,
        actor_id=actor.user_id,
        operation="proposals.decisions",
        key=idempotency_key,
        payload={"proposal_id": proposal_id, **payload.model_dump()},
        status_code=200,
        action=lambda: proposal_workflow.record_store_decision(
            db, actor, proposal_id, payload.revision, payload.choice, _trace_id(request)
        ),
    )


@router.post(
    "/proposals/{proposal_id}/commit",
    response_model=ProposalCommitResponse,
    summary="Pengesahan distributor dan penukaran dua slot atomik",
)
def commit_proposal(
    proposal_id: str,
    payload: ProposalCommitRequest,
    request: Request,
    actor: SessionActor = Depends(distributor_write),
    idempotency_key: str = Depends(require_idempotency_key),
    db: Session = Depends(get_api_session),
):
    return run_idempotent(
        db,
        actor_id=actor.user_id,
        operation="proposals.commit",
        key=idempotency_key,
        payload={"proposal_id": proposal_id, **payload.model_dump()},
        status_code=200,
        action=lambda: proposal_workflow.commit_proposal(
            db, actor, proposal_id, payload.revision, _trace_id(request)
        ),
    )


@router.get(
    "/proposals/{proposal_id}/history",
    response_model=ProposalHistoryResponse,
    summary="Riwayat peristiwa sesuai hak akses pemanggil",
)
def get_proposal_history(
    proposal_id: str,
    request: Request,
    actor: SessionActor = Depends(require_session_actor),
    db: Session = Depends(get_api_session),
):
    return proposal_workflow.get_history(db, actor, proposal_id, _trace_id(request))
