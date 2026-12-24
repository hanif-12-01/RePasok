"""Helper format kesalahan standar FastAPI (Draf Teknis 0.1 hlm. 8).

Bentuk kesalahan seragam: {"code": ..., "message": ..., "trace_id": ...}.
"""

from __future__ import annotations

import uuid

from fastapi.responses import JSONResponse


class ApiError(Exception):
    """Kesalahan bisnis dengan kode mesin yang stabil."""

    def __init__(
        self, status_code: int, code: str, message: str, headers: dict[str, str] | None = None
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.headers = headers


def not_found() -> ApiError:
    # Pesan sama untuk "tidak ada" dan "di luar lingkup" agar keberadaan objek tidak bocor.
    return ApiError(404, "NOT_FOUND", "Objek tidak ditemukan.")


def new_trace_id() -> str:
    return f"req-{uuid.uuid4().hex[:12]}"


def rate_limited(message: str, retry_after: int) -> ApiError:
    return ApiError(429, "RATE_LIMITED", message, {"Retry-After": str(retry_after)})


def error_response(
    status_code: int,
    code: str,
    message: str,
    trace_id: str | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        headers=headers,
        content={
            "code": code,
            "message": message,
            "trace_id": trace_id or new_trace_id(),
        },
    )


def not_implemented(endpoint_label: str) -> JSONResponse:
    return error_response(
        status_code=501,
        code="NOT_IMPLEMENTED",
        message=f"Endpoint '{endpoint_label}' belum diimplementasikan.",
    )
