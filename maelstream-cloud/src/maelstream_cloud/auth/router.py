"""Endpoints /auth/*."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from maelstream_cloud.auth import service
from maelstream_cloud.auth.deps import get_current_user
from maelstream_cloud.auth.schemas import (
    LoginIn,
    PublicKeyOut,
    RefreshIn,
    RegisterIn,
    TokenPairOut,
    UserOut,
)
from maelstream_cloud.db import get_db
from maelstream_cloud.models import User
from maelstream_cloud.models.base import utcnow
from maelstream_cloud.security.keys import public_key_pem

router = APIRouter(prefix="/auth", tags=["auth"])


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


def _token_response(pair: service.TokenPair) -> TokenPairOut:
    return TokenPairOut(
        access_token=pair.access_token,
        expires_in=max(0, int((pair.access_expires_at - utcnow()).total_seconds())),
        refresh_token=pair.refresh_token,
        refresh_expires_at=pair.refresh_expires_at,
    )


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=UserOut)
def register(body: RegisterIn, db: Session = Depends(get_db)) -> User:
    """Crea una cuenta. Después hay que hacer login para obtener los tokens."""
    try:
        return service.register(db, body.email, body.password, body.display_name)
    except service.EmailAlreadyRegisteredError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ese email ya está registrado") from exc
    except service.WeakPasswordError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


@router.post("/login", response_model=TokenPairOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)) -> TokenPairOut:
    try:
        pair = service.login(db, body.email, body.password, _user_agent(request))
    except service.InvalidCredentialsError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email o contraseña incorrectos") from exc
    except service.InactiveUserError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "La cuenta está desactivada") from exc
    return _token_response(pair)


@router.post("/refresh", response_model=TokenPairOut)
def refresh(body: RefreshIn, request: Request, db: Session = Depends(get_db)) -> TokenPairOut:
    """Cambia el refresh token por uno nuevo. El anterior deja de servir."""
    try:
        pair = service.refresh(db, body.refresh_token, _user_agent(request))
    except service.InvalidRefreshTokenError as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Sesión caducada: vuelve a iniciar sesión"
        ) from exc
    except service.InactiveUserError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "La cuenta está desactivada") from exc
    return _token_response(pair)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(body: RefreshIn, db: Session = Depends(get_db)) -> Response:
    service.logout(db, body.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.get("/public-key", response_model=PublicKeyOut)
def public_key() -> PublicKeyOut:
    """Clave pública para verificar los tokens firmados por este servidor."""
    return PublicKeyOut(public_key_pem=public_key_pem())
