from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maelstream_engine.models.base import Base, TimestampMixin, enum_column
from maelstream_engine.models.enums import Layout

if TYPE_CHECKING:
    from maelstream_engine.models.channel import Channel
    from maelstream_engine.models.social_account import SocialAccount
    from maelstream_engine.models.stream import Stream


class Profile(TimestampMixin, Base):
    """Un creador gestionado desde esta instalación. Todo lo demás cuelga de aquí."""

    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    avatar_path: Mapped[str | None] = mapped_column(String(500))
    default_layout: Mapped[Layout] = mapped_column(enum_column(Layout), default=Layout.FACECAM_TOP)
    subtitle_style: Mapped[str] = mapped_column(String(40), default="classic")
    auto_mode: Mapped[bool] = mapped_column(default=False)

    channels: Mapped[list[Channel]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", passive_deletes=True
    )
    social_accounts: Mapped[list[SocialAccount]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", passive_deletes=True
    )
    streams: Mapped[list[Stream]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<Profile id={self.id} name={self.name!r}>"
