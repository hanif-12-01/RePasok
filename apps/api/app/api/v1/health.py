"""Kesiapan layanan untuk pemantauan dan uji setelah deploy."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.agent.ports import ModelClient
from app.services.agent_runner import get_agent_model
from app.services.readiness import readiness_report

router = APIRouter()


@router.get("/ready", summary="Kesiapan database, migrasi, hak role, dan pekerja")
def ready(model: ModelClient | None = Depends(get_agent_model)) -> JSONResponse:
    report = readiness_report(model)
    return JSONResponse(report, status_code=503 if report["status"] == "not_ready" else 200)
