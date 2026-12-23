"""Entrypoint FastAPI — RePasok (sebelumnya TukarGiliran; Setup Awal)."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError

from app.api.errors import error_response
from app.api.v1 import api_v1_router
from app.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="RePasok API (Setup Awal)",
        version="0.1.0a0",
        description=(
            "Kerangka awal kontrak HTTP `/api/v1` RePasok (sebelumnya TukarGiliran), "
            "berdasarkan laporan sumber TukarGiliran / Draf Teknis 0.1. "
            "Seluruh endpoint bisnis saat ini mengembalikan 501 Not Implemented."
        ),
    )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException):
        code_map = {
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            409: "CONFLICT",
            410: "EXPIRED",
            422: "VALIDATION_ERROR",
            429: "RATE_LIMITED",
        }
        return error_response(
            status_code=exc.status_code,
            code=code_map.get(exc.status_code, "HTTP_ERROR"),
            message=str(exc.detail),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError):
        return error_response(
            status_code=422,
            code="VALIDATION_ERROR",
            message=f"Validasi input gagal ({len(exc.errors())} kesalahan).",
        )

    @app.get("/health", tags=["health"])
    def healthcheck() -> dict[str, object]:
        return {
            "status": "ok",
            "service": "repasok-api",
            "stage": "scaffold",
            "app_env": settings.app_env,
            "db_checked": False,
        }

    # TODO: Tambahkan middleware CORS terbatas, CSRF untuk cookie sesi, dan rate limiting.
    app.include_router(api_v1_router)
    return app


app = create_app()
