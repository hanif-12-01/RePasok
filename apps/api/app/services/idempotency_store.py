"""Penyimpanan dan pemutaran ulang respons untuk `Idempotency-Key`.

Kunci diklaim lebih dulu dengan INSERT ... ON CONFLICT DO NOTHING di transaksi yang sama
dengan perubahan datanya. Permintaan kembar yang datang bersamaan akan menunggu di INSERT
sampai transaksi pertama selesai, lalu memutar ulang responsnya (atau menjalankan sendiri
bila yang pertama gagal). Respons galat tidak disimpan karena transaksinya dibatalkan.

Pengecualian: `PersistThenFail` menyimpan perubahan data (mis. usulan menjadi STALE) lalu
menjawab galat. Klaim kuncinya dihapus, jadi ulangan dijalankan lagi, bukan diputar ulang.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.models.entities import IdempotencyRequest
from app.services.common import new_id, utc_now
from app.services.idempotency import hash_request_payload


class PersistThenFail(Exception):
    """Perubahan yang sudah dibuat `action` wajib tersimpan walau permintaannya ditolak."""

    def __init__(self, error: ApiError) -> None:
        super().__init__(error.message)
        self.error = error


def run_idempotent(
    db: Session,
    *,
    actor_id: str,
    operation: str,
    key: str,
    payload: dict[str, Any],
    status_code: int,
    action: Callable[[], BaseModel],
) -> JSONResponse:
    """Jalankan `action` paling banyak sekali per kunci, lalu commit bersama respons tersimpannya.

    `payload` wajib memuat ID objek dari jalur URL agar kunci yang sama tidak bisa dipakai
    untuk objek lain.
    """
    request_hash = hash_request_payload(payload)
    row_id = new_id("idem")
    claimed = db.execute(
        insert(IdempotencyRequest)
        .values(
            id=row_id,
            actor_id=actor_id,
            operation=operation,
            idempotency_key=key,
            request_hash=request_hash,
            status_code=status_code,
            response_body={},
            created_at=utc_now(),
        )
        .on_conflict_do_nothing(index_elements=["actor_id", "operation", "idempotency_key"])
        .returning(IdempotencyRequest.id)
    ).scalar_one_or_none()

    if claimed is None:
        stored = db.execute(
            select(
                IdempotencyRequest.request_hash,
                IdempotencyRequest.status_code,
                IdempotencyRequest.response_body,
            ).where(
                IdempotencyRequest.actor_id == actor_id,
                IdempotencyRequest.operation == operation,
                IdempotencyRequest.idempotency_key == key,
            )
        ).one()
        if stored.request_hash != request_hash:
            raise ApiError(
                409,
                "IDEMPOTENCY_KEY_REUSED",
                "Idempotency-Key sudah dipakai untuk permintaan dengan isi berbeda.",
            )
        return JSONResponse(status_code=stored.status_code, content=stored.response_body)

    try:
        body = action().model_dump(mode="json")
    except PersistThenFail as exc:
        db.execute(delete(IdempotencyRequest).where(IdempotencyRequest.id == row_id))
        db.commit()
        raise exc.error from None
    db.execute(update(IdempotencyRequest).where(IdempotencyRequest.id == row_id).values(response_body=body))
    db.commit()
    return JSONResponse(status_code=status_code, content=body)
