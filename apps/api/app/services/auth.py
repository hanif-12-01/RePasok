"""Login, sesi berbasis database, dan identitas pelaku dari sesi."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.entities import AuthSession, Membership, User
from app.services.common import utc_now
from app.services.security import hash_password, hash_session_token, new_token, verify_password

SESSION_TTL = timedelta(hours=8)
MIN_SECRET_LENGTH = 32


@dataclass(frozen=True)
class SessionActor:
    user_id: str
    distributor_id: str
    store_id: str | None
    role: str
    csrf_token: str
    token_hash: str


def _session_secret() -> str:
    settings = get_settings()
    secret = settings.session_secret
    if not secret:
        raise RuntimeError("SESSION_SECRET belum diatur.")
    if settings.app_env != "local" and (
        len(secret) < MIN_SECRET_LENGTH or secret.startswith("CHANGE_ME")
    ):
        raise RuntimeError("SESSION_SECRET di luar lingkungan lokal wajib acak, minimal 32 karakter.")
    return secret


@lru_cache(maxsize=1)
def _dummy_password_hash() -> str:
    return hash_password(new_token())


def _find_membership(db: Session, user_id: str) -> Membership | None:
    return db.scalars(
        select(Membership).where(Membership.user_id == user_id).order_by(Membership.id).limit(1)
    ).first()


def authenticate(db: Session, username: str, password: str) -> Membership | None:
    user = db.scalars(select(User).where(User.username == username)).first()
    # Tetap hitung scrypt bila pengguna tidak ada agar waktu respons tidak membocorkan nama akun.
    encoded = user.password_hash if user else _dummy_password_hash()
    if not verify_password(password, encoded) or user is None:
        return None
    return _find_membership(db, user.id)


def create_session(db: Session, user_id: str) -> tuple[str, str]:
    """Buat sesi baru; kembalikan (token cookie, token CSRF). Pemanggil yang commit."""
    now = utc_now()
    db.execute(delete(AuthSession).where(AuthSession.user_id == user_id, AuthSession.expires_at <= now))
    token = new_token()
    csrf_token = new_token()
    db.add(
        AuthSession(
            token_hash=hash_session_token(token, _session_secret()),
            user_id=user_id,
            csrf_token=csrf_token,
            expires_at=now + SESSION_TTL,
            created_at=now,
        )
    )
    return token, csrf_token


def delete_session(db: Session, token_hash: str) -> None:
    db.execute(delete(AuthSession).where(AuthSession.token_hash == token_hash))


def delete_session_by_token(db: Session, token: str) -> None:
    delete_session(db, hash_session_token(token, _session_secret()))


def resolve_session(db: Session, token: str) -> SessionActor | None:
    token_hash = hash_session_token(token, _session_secret())
    record = db.get(AuthSession, token_hash)
    if record is None or record.expires_at <= utc_now():
        return None
    membership = _find_membership(db, record.user_id)
    if membership is None:
        return None
    return SessionActor(
        user_id=record.user_id,
        distributor_id=membership.distributor_id,
        store_id=membership.store_id,
        role=membership.role,
        csrf_token=record.csrf_token,
        token_hash=token_hash,
    )
