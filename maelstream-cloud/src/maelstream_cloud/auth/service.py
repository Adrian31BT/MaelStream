"""Lógica de cuentas y sesiones. No sabe nada de HTTP: lanza errores de dominio."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maelstream_cloud.config import get_settings
from maelstream_cloud.models import AuthSession, User
from maelstream_cloud.models.base import utcnow
from maelstream_cloud.security import passwords, tokens

# --- Errores ---------------------------------------------------------------------------


class AuthError(Exception):
    pass


class EmailAlreadyRegisteredError(AuthError):
    pass


class WeakPasswordError(AuthError):
    pass


class InvalidCredentialsError(AuthError):
    pass


class InactiveUserError(AuthError):
    pass


class InvalidRefreshTokenError(AuthError):
    pass


# --- Resultado -------------------------------------------------------------------------


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    access_expires_at: datetime
    refresh_token: str
    refresh_expires_at: datetime


# --- Utilidades ------------------------------------------------------------------------


def normalize_email(email: str) -> str:
    return email.strip().lower()


def _check_password_policy(password: str) -> None:
    s = get_settings()
    if len(password) < s.password_min_length:
        raise WeakPasswordError(
            f"La contraseña debe tener al menos {s.password_min_length} caracteres"
        )
    if len(password) > s.password_max_length:
        raise WeakPasswordError(
            f"La contraseña no puede tener más de {s.password_max_length} caracteres"
        )
    if password.strip() == "" or len(set(password)) < 4:
        raise WeakPasswordError("La contraseña es demasiado simple")


def _new_session(db: Session, user: User, user_agent: str | None) -> tuple[AuthSession, str]:
    raw = tokens.new_refresh_token()
    session = AuthSession(
        user_id=user.id,
        token_hash=tokens.hash_refresh_token(raw),
        user_agent=(user_agent or "")[:300] or None,
        expires_at=utcnow() + timedelta(days=get_settings().refresh_token_ttl_days),
    )
    db.add(session)
    db.flush()
    return session, raw


def _token_pair(user: User, session: AuthSession, raw_refresh: str) -> TokenPair:
    access = tokens.create_access_token(user.id)
    return TokenPair(access.token, access.expires_at, raw_refresh, session.expires_at)


# --- Casos de uso ----------------------------------------------------------------------


def register(db: Session, email: str, password: str, display_name: str | None = None) -> User:
    email = normalize_email(email)
    _check_password_policy(password)
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise EmailAlreadyRegisteredError(email)

    user = User(
        email=email,
        password_hash=passwords.hash_password(password),
        display_name=(display_name or "").strip() or None,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:  # dos registros simultáneos con el mismo email
        db.rollback()
        raise EmailAlreadyRegisteredError(email) from exc
    return user


def login(db: Session, email: str, password: str, user_agent: str | None = None) -> TokenPair:
    user = db.scalar(select(User).where(User.email == normalize_email(email)))
    # verify_password se ejecuta aunque el usuario no exista (mismo tiempo de respuesta)
    if not passwords.verify_password(user.password_hash if user else None, password) or not user:
        raise InvalidCredentialsError()
    if not user.is_active:
        raise InactiveUserError()

    if passwords.needs_rehash(user.password_hash):
        user.password_hash = passwords.hash_password(password)
    user.last_login_at = utcnow()

    session, raw = _new_session(db, user, user_agent)
    pair = _token_pair(user, session, raw)
    db.commit()
    return pair


def refresh(db: Session, raw_refresh: str, user_agent: str | None = None) -> TokenPair:
    """Cambia un refresh token por uno nuevo (rotación) y un access token nuevo."""
    now = utcnow()
    session = db.scalar(
        select(AuthSession)
        .where(AuthSession.token_hash == tokens.hash_refresh_token(raw_refresh))
        .with_for_update()
    )
    if session is None:
        raise InvalidRefreshTokenError()

    if session.revoked_at is not None:
        if session.replaced_by_id is not None:
            # Token ya rotado usado otra vez: alguien lo ha copiado. Cerrar todo.
            revoke_all_sessions(db, session.user_id)
            db.commit()
        raise InvalidRefreshTokenError()

    if session.expires_at <= now:
        raise InvalidRefreshTokenError()

    user = session.user
    if not user.is_active:
        raise InactiveUserError()

    new_session, raw = _new_session(db, user, user_agent or session.user_agent)
    session.revoked_at = now
    session.replaced_by_id = new_session.id
    pair = _token_pair(user, new_session, raw)
    db.commit()
    return pair


def logout(db: Session, raw_refresh: str) -> None:
    """Cierra la sesión de ese refresh token. Si no existe o ya estaba cerrada, no hace nada."""
    session = db.scalar(
        select(AuthSession).where(AuthSession.token_hash == tokens.hash_refresh_token(raw_refresh))
    )
    if session is not None and session.revoked_at is None:
        session.revoked_at = utcnow()
        db.commit()


def revoke_all_sessions(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )


def get_active_user(db: Session, user_id: uuid.UUID) -> User | None:
    user = db.get(User, user_id)
    return user if user is not None and user.is_active else None
