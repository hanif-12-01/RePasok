"""Endpoint sesi: login, me, logout.

Login tidak memerlukan CSRF maupun Idempotency-Key. Logout memerlukan CSRF.
Body non-JSON (mis. form lintas situs) ditolak validasi FastAPI.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, require_csrf, require_session_actor
from app.api.errors import ApiError, rate_limited
from app.config import get_settings
from app.db import get_api_session
from app.schemas.contracts import AuthResponse, LoginRequest
from app.services.auth import (
    SESSION_TTL,
    SessionActor,
    authenticate,
    create_session,
    delete_session,
    delete_session_by_token,
)
from app.services.rate_limit import login_limiter

router = APIRouter(prefix="/auth")


def _cookie_flags() -> dict[str, object]:
    return {
        "httponly": True,
        "secure": get_settings().app_env != "local",
        "samesite": "lax",
        "path": "/",
    }


@router.post("/login", response_model=AuthResponse, summary="Masuk dan buat sesi cookie")
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_api_session)):
    # Dihitung sebelum sandi diperiksa agar permintaan serentak pun tetap terbatas.
    wait = login_limiter.attempt(payload.username)
    if wait:
        raise rate_limited(f"Terlalu banyak percobaan masuk. Coba lagi dalam {wait} detik.", wait)
    membership = authenticate(db, payload.username, payload.password)
    if membership is None:
        raise ApiError(401, "INVALID_CREDENTIALS", "Nama pengguna atau kata sandi salah.")
    login_limiter.reset(payload.username)
    previous = request.cookies.get(SESSION_COOKIE)
    if previous:
        delete_session_by_token(db, previous)
    token, csrf_token = create_session(db, membership.user_id)
    db.commit()
    response.set_cookie(
        SESSION_COOKIE, token, max_age=int(SESSION_TTL.total_seconds()), **_cookie_flags()
    )
    response.headers["Cache-Control"] = "no-store"
    return AuthResponse(
        user_id=membership.user_id,
        role=membership.role,
        store_id=membership.store_id,
        distributor_id=membership.distributor_id,
        csrf_token=csrf_token,
    )


@router.get("/me", response_model=AuthResponse, summary="Identitas sesi aktif")
def me(response: Response, actor: SessionActor = Depends(require_session_actor)):
    response.headers["Cache-Control"] = "no-store"
    return AuthResponse(
        user_id=actor.user_id,
        role=actor.role,
        store_id=actor.store_id,
        distributor_id=actor.distributor_id,
        csrf_token=actor.csrf_token,
    )


@router.post("/logout", status_code=204, summary="Akhiri sesi")
def logout(actor: SessionActor = Depends(require_csrf), db: Session = Depends(get_api_session)):
    delete_session(db, actor.token_hash)
    db.commit()
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, **_cookie_flags())
    return response
