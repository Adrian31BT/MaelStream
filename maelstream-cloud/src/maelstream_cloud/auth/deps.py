"""Dependencias de FastAPI: obtener el usuario autenticado de la petición."""

from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from maelstream_cloud.auth import service
from maelstream_cloud.db import get_db
from maelstream_cloud.models import User
from maelstream_cloud.security.tokens import InvalidAccessTokenError, decode_access_token

_bearer = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise _unauthorized("Falta el token de acceso")
    try:
        user_id = decode_access_token(credentials.credentials)
    except InvalidAccessTokenError as exc:
        raise _unauthorized("Token de acceso inválido o caducado") from exc
    user = service.get_active_user(db, user_id)
    if user is None:
        raise _unauthorized("La cuenta no existe o está desactivada")
    return user
