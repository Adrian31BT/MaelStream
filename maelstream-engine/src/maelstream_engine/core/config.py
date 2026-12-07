"""Configuración del engine.

Se lee de variables de entorno con prefijo ``MAELSTREAM_`` y, en desarrollo, del
archivo ``.env`` (raíz del repo o carpeta actual). Ver ``.env.example``.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_NAME = "MaelStream"


def default_data_dir() -> Path:
    """``%APPDATA%\\MaelStream`` en Windows; ``~/.maelstream`` en otros sistemas."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / APP_NAME
    return Path.home() / f".{APP_NAME.lower()}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MAELSTREAM_",
        # El último que exista tiene prioridad.
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["dev", "prod"] = "prod"
    log_level: str = "INFO"

    data_dir: Path = Field(default_factory=default_data_dir)
    # Carpeta de videos. Si no se define, va dentro de data_dir. Se puede mover a otro disco.
    media_dir: Path | None = None

    # Transcripción (faster-whisper). El modelo se descarga solo la primera vez.
    # tiny/base/small son rápidos pero imprecisos; large-v3-turbo es el equilibrio recomendado.
    whisper_model: str = "large-v3-turbo"
    whisper_language: str | None = None  # None = detectar solo; "es" para forzar español

    api_host: str = "127.0.0.1"
    api_port: int = 8765

    anthropic_api_key: SecretStr | None = Field(default=None, validation_alias="ANTHROPIC_API_KEY")

    @field_validator("data_dir", "media_dir")
    @classmethod
    def _absolute(cls, value: Path | None) -> Path | None:
        return value.expanduser().resolve() if value is not None else None

    @field_validator("log_level")
    @classmethod
    def _upper(cls, value: str) -> str:
        return value.upper()

    @property
    def db_path(self) -> Path:
        return self.data_dir / "maelstream.db"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.db_path.as_posix()}"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def models_dir(self) -> Path:
        """Modelos descargados (Whisper, etc.)."""
        return self.data_dir / "models"

    @property
    def media_root(self) -> Path:
        return self.media_dir or self.data_dir / "media"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
