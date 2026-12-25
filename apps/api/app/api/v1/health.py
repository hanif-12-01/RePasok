"""Kesiapan layanan untuk pemantauan dan uji setelah deploy."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.services.readiness import readiness_report

router = APIRouter()


@router.get("/ready", summary="Kesiapan database, migrasi, hak role, dan pekerja")
def ready() -> JSONResponse:
    report = readiness_report()
    return JSONResponse(report, status_code=503 if report["status"] == "not_ready" else 200)
