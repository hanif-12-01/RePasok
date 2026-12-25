"""Entrypoint FastAPI — RePasok (sebelumnya TukarGiliran)."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import DataError, OperationalError
from starlette.exceptions import HTTPException

from app.api.errors import ApiError, error_response, new_trace_id
from app.api.v1 import api_v1_router
from app.config import get_settings

logger = logging.getLogger("repasok.api")

HTTP_CODES = {
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    410: "EXPIRED",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
}


def _trace_id(request: Request) -> str | None:
    return getattr(request.state, "trace_id", None)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="RePasok API",
        version="0.1.0a0",
        description="Kontrak HTTP `/api/v1` RePasok (sebelumnya TukarGiliran).",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Content-Type", "Idempotency-Key", "X-CSRF-Token"],
    )

    @app.middleware("http")
    async def assign_trace_id(request: Request, call_next):
        request.state.trace_id = new_trace_id()
        response = await call_next(request)
        # Jawaban berisi data akun; CDN atau proksi di depan `api` tidak boleh menyimpannya.
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, exc: ApiError):
        return error_response(exc.status_code, exc.code, exc.message, _trace_id(request), exc.headers)

    # Handler Starlette juga mencakup 404/405 untuk jalur yang tidak terdaftar.
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        return error_response(
            exc.status_code,
            HTTP_CODES.get(exc.status_code, "HTTP_ERROR"),
            str(exc.detail),
            _trace_id(request),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        return error_response(
            422,
            "VALIDATION_ERROR",
            f"Validasi input gagal ({len(exc.errors())} kesalahan).",
            _trace_id(request),
        )

    @app.exception_handler(DataError)
    async def data_error_handler(request: Request, _exc: DataError):
        return error_response(422, "VALIDATION_ERROR", "Nilai input tidak dapat disimpan.", _trace_id(request))

    @app.exception_handler(OperationalError)
    async def database_unavailable_handler(request: Request, exc: OperationalError):
        logger.error("database tidak tersedia trace_id=%s: %s", _trace_id(request), exc.orig)
        return error_response(503, "SERVICE_UNAVAILABLE", "Database sedang tidak tersedia.", _trace_id(request))

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception):
        logger.error("galat tak tertangani trace_id=%s", _trace_id(request), exc_info=exc)
        return error_response(500, "INTERNAL_ERROR", "Terjadi kesalahan di server.", _trace_id(request))

    @app.get("/health", tags=["health"])
    def healthcheck() -> dict[str, object]:
        # Hanya liveness proses; koneksi database tidak diperiksa.
        return {
            "status": "ok",
            "service": "repasok-api",
            "app_env": settings.app_env,
            "db_checked": False,
        }

    app.include_router(api_v1_router)
    return app


app = create_app()
