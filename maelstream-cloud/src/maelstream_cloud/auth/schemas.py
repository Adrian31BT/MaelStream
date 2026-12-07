"""Datos de entrada y salida de los endpoints de autenticación."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

# Límite duro contra cuerpos enormes; la política real la aplica el servicio.
_PASSWORD_FIELD = Field(min_length=1, max_length=1024)


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = _PASSWORD_FIELD
    display_name: str | None = Field(default=None, max_length=80)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = _PASSWORD_FIELD


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=200)


class TokenPairOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Segundos hasta que caduca el access token")
    refresh_token: str
    refresh_expires_at: datetime


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str | None
    created_at: datetime


class PublicKeyOut(BaseModel):
    algorithm: Literal["EdDSA"] = "EdDSA"
    public_key_pem: str
