from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from maelstream_engine.models.base import Base, TimestampMixin


class AppSetting(TimestampMixin, Base):
    """Ajuste global de la instalación (clave → valor JSON)."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)
