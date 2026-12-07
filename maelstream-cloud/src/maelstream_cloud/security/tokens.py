"""Access tokens (JWT Ed25519, cortos) y refresh tokens (aleatorios, largos)."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

import jwt

from maelstream_cloud.config import get_settings
from maelstream_cloud.models.base import utcnow
from maelstream_cloud.security.keys import get_private_key, get_public_key

ALGORITHM = "EdDSA"
ACCESS_TOKEN_TYPE = "access"


class InvalidAccessTokenError(Exception):
    pass


@dataclass(frozen=True)
class AccessToken:
    token: str
    expires_at: datetime


def create_access_token(user_id: uuid.UUID) -> AccessToken:
    s = get_settings()
    now = utcnow()
    expires_at = now + timedelta(minutes=s.access_token_ttl_minutes)
    claims = {
        "sub": str(user_id),
        "iss": s.jwt_issuer,
        "iat": now,
        "exp": expires_at,
        "jti": uuid.uuid4().hex,
        "typ": ACCESS_TOKEN_TYPE,
    }
    return AccessToken(jwt.encode(claims, get_private_key(), algorithm=ALGORITHM), expires_at)


def decode_access_token(token: str) -> uuid.UUID:
    """Devuelve el id del usuario si el token es válido; si no, lanza InvalidAccessTokenError."""
    try:
        claims = jwt.decode(
            token,
            get_public_key(),
            algorithms=[ALGORITHM],
            issuer=get_settings().jwt_issuer,
            options={"require": ["sub", "exp", "iat", "iss", "typ"]},
        )
        if claims["typ"] != ACCESS_TOKEN_TYPE:
            raise InvalidAccessTokenError("Tipo de token incorrecto")
        return uuid.UUID(claims["sub"])
    except (jwt.PyJWTError, ValueError) as exc:
        raise InvalidAccessTokenError(str(exc)) from exc


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(raw: str) -> str:
    """El refresh token es aleatorio y largo: basta sha256 (no necesita Argon2)."""
    return hashlib.sha256(raw.encode()).hexdigest()
