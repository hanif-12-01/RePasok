"""Helper format kesalahan standar FastAPI (Draf Teknis 0.1 hlm. 8).

Bentuk kesalahan seragam: {"code": ..., "message": ..., "trace_id": ...}.
"""

from __future__ import annotations

import uuid

from fastapi.responses import JSONResponse


def new_trace_id() -> str:
    return f"req-{uuid.uuid4().hex[:12]}"


def error_response(status_code: int, code: str, message: str, trace_id: str | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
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
        message=(
            f"Setup awal: endpoint '{endpoint_label}' belum diimplementasikan "
            "(menunggu validasi asumsi, autentikasi, dan koneksi database)."
        ),
    )
