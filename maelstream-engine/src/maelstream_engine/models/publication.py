from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maelstream_engine.models.base import Base, TimestampMixin, enum_column
from maelstream_engine.models.enums import PublicationStatus

if TYPE_CHECKING:
    from maelstream_engine.models.clip import Clip
    from maelstream_engine.models.social_account import SocialAccount


class Publication(TimestampMixin, Base):
    """Un clip programado o publicado en una cuenta de red social."""

    __tablename__ = "publications"
    __table_args__ = (Index("ix_publications_status_scheduled", "status", "scheduled_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    clip_id: Mapped[int] = mapped_column(ForeignKey("clips.id", ondelete="CASCADE"))
    social_account_id: Mapped[int] = mapped_column(
        ForeignKey("social_accounts.id", ondelete="CASCADE")
    )
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[PublicationStatus] = mapped_column(
        enum_column(PublicationStatus), default=PublicationStatus.SCHEDULED
    )
    external_id: Mapped[str | None] = mapped_column(String(200))
    attempts: Mapped[int] = mapped_column(default=0)
    error: Mapped[str | None] = mapped_column(Text)

    clip: Mapped[Clip] = relationship(back_populates="publications")
    social_account: Mapped[SocialAccount] = relationship(back_populates="publications")
