"""Dependency autentikasi sesi, peran, CSRF, dan Idempotency-Key.

Aturan Draf Teknis 0.1 hlm. 8 & 11:
- Identitas & peran wajib dibaca dari sesi cookie HttpOnly (bukan dari body klien).
- Wajib perlindungan CSRF untuk mutasi berbasis cookie.
- Wajib memeriksa kepemilikan pada setiap objek (dilakukan di tiap endpoint).
- Wajib header `Idempotency-Key` pada setiap POST dan PATCH bisnis.
"""

from __future__ import annotations

import hmac

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.db import get_api_session
from app.services.auth import SessionActor, resolve_session

SESSION_COOKIE = "repasok_session"
MAX_IDEMPOTENCY_KEY_LENGTH = 128


def require_idempotency_key(
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> str:
    if not idempotency_key or not idempotency_key.strip():
        raise HTTPException(
            status_code=422,
            detail="Header Idempotency-Key wajib diisi pada permintaan POST/PATCH.",
        )
    key = idempotency_key.strip()
    if len(key) > MAX_IDEMPOTENCY_KEY_LENGTH:
        raise HTTPException(status_code=422, detail="Header Idempotency-Key terlalu panjang.")
    return key


def require_session_actor(request: Request, db: Session = Depends(get_api_session)) -> SessionActor:
    token = request.cookies.get(SESSION_COOKIE)
    actor = resolve_session(db, token) if token else None
    if actor is None:
        raise ApiError(401, "UNAUTHORIZED", "Sesi tidak valid atau sudah berakhir. Silakan masuk kembali.")
    return actor


def require_csrf(
    actor: SessionActor = Depends(require_session_actor),
    csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> SessionActor:
    """Wajib dipakai pada setiap mutasi selain login."""
    if not csrf_token or not hmac.compare_digest(csrf_token.encode(), actor.csrf_token.encode()):
        raise ApiError(403, "CSRF_INVALID", "Token CSRF tidak ada atau tidak cocok.")
    return actor


def _ensure_role(actor: SessionActor, role: str) -> SessionActor:
    if actor.role != role:
        raise ApiError(403, "FORBIDDEN", "Aksi ini di luar peran akun Anda.")
    return actor


def distributor_read(actor: SessionActor = Depends(require_session_actor)) -> SessionActor:
    return _ensure_role(actor, "DISTRIBUTOR")


def distributor_write(actor: SessionActor = Depends(require_csrf)) -> SessionActor:
    return _ensure_role(actor, "DISTRIBUTOR")


def store_read(actor: SessionActor = Depends(require_session_actor)) -> SessionActor:
    return _ensure_role(actor, "STORE")


def store_write(actor: SessionActor = Depends(require_csrf)) -> SessionActor:
    return _ensure_role(actor, "STORE")
