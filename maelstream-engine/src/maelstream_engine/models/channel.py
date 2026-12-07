from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maelstream_engine.models.base import Base, TimestampMixin, enum_column
from maelstream_engine.models.enums import Platform

if TYPE_CHECKING:
    from maelstream_engine.models.profile import Profile
    from maelstream_engine.models.stream import Stream


class Channel(TimestampMixin, Base):
    """Canal de origen de los streams (p. ej. el canal de Kick del perfil)."""

    __tablename__ = "channels"
    __table_args__ = (UniqueConstraint("profile_id", "platform", "handle"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"))
    platform: Mapped[Platform] = mapped_column(enum_column(Platform))
    handle: Mapped[str] = mapped_column(String(100))
    external_id: Mapped[str | None] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(default=True)

    profile: Mapped[Profile] = relationship(back_populates="channels")
    streams: Mapped[list[Stream]] = relationship(back_populates="channel")

    def __repr__(self) -> str:
        return f"<Channel id={self.id} {self.platform}:{self.handle}>"
