"""Kerangka dependency autentikasi sesi, CSRF, dan Idempotency-Key.

Aturan Draf Teknis 0.1 hlm. 8 & 11:
- Identitas & peran wajib dibaca dari sesi cookie HttpOnly + Secure (bukan dari body klien).
- Wajib perlindungan CSRF untuk mutasi berbasis cookie.
- Wajib memeriksa kepemilikan pada setiap objek (cegah kebocoran data lintas toko).
- Wajib header `Idempotency-Key` pada setiap POST dan PATCH.
"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Header, HTTPException


@dataclass(frozen=True)
class SessionActor:
    user_id: str
    distributor_id: str
    store_id: str | None
    role: str


def require_idempotency_key(
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> str:
    if not idempotency_key or not idempotency_key.strip():
        raise HTTPException(
            status_code=422,
            detail="Header Idempotency-Key wajib diisi pada permintaan POST/PATCH.",
        )
    return idempotency_key.strip()


def require_session_actor() -> SessionActor:
    """Stub: TODO implementasikan verifikasi cookie sesi HttpOnly + Secure + CSRF."""
    raise NotImplementedError(
        "Setup awal: verifikasi sesi & peran pengguna belum diimplementasikan."
    )
