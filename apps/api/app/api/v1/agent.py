"""`POST /agent/run`: menjalankan agen saat diminta (server tanpa pekerja terus-menerus)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agent.ports import ModelClient
from app.agent.worker import build_store
from app.api.deps import require_csrf
from app.api.errors import ApiError
from app.config import get_settings
from app.db import get_api_session
from app.schemas.contracts import AgentRunResponse
from app.services.agent_runner import get_agent_model, run_pending_jobs
from app.services.auth import SessionActor

router = APIRouter()


@router.post(
    "/agent/run",
    response_model=AgentRunResponse,
    summary="Kerjakan analisis yang menunggu; dijawab setelah selesai",
)
def run_agent(
    _actor: SessionActor = Depends(require_csrf),
    model: ModelClient | None = Depends(get_agent_model),
    db: Session = Depends(get_api_session),
) -> AgentRunResponse:
    # Peran apa pun boleh: tindakan toko juga mengantrekan analisis ulang. Permintaan ini
    # hanya mengerjakan tugas yang sudah ada di antrean dan tidak menerima masukan.
    if not get_settings().agent_on_demand:
        return AgentRunResponse(mode="worker", processed=0)
    if model is None:  # jangan mengklaim tugas bila model tidak bisa dipanggil
        raise ApiError(503, "MODEL_UNAVAILABLE", "Model belum disiapkan; analisis tetap dalam antrean.")
    db.close()  # pemeriksaan sesi selesai; jangan tahan koneksi selama model bekerja
    return AgentRunResponse(mode="on_demand", processed=run_pending_jobs(build_store(), model))
