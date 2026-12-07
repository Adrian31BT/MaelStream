"""Configuración del servidor: variables de entorno con prefijo ``CLOUD_`` y ``.env``."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CLOUD_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["dev", "test", "prod"] = "dev"

    database_url: str = "postgresql+pg8000://maelstream:maelstream@localhost:5433/maelstream"

    # Firma de tokens (Ed25519). En dev/test se crea sola si no existe.
    jwt_private_key_file: Path = Path(".secrets/jwt_ed25519.pem")
    jwt_issuer: str = "maelstream-cloud"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 30

    password_min_length: int = 10
    password_max_length: int = 128

    @property
    def can_create_signing_key(self) -> bool:
        return self.env != "prod"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
