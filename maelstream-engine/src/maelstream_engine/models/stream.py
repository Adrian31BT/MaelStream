from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maelstream_engine.models.base import Base, TimestampMixin, enum_column
from maelstream_engine.models.enums import StreamSource, StreamStatus

if TYPE_CHECKING:
    from maelstream_engine.models.channel import Channel
    from maelstream_engine.models.chat_message import ChatMessage
    from maelstream_engine.models.clip import Clip
    from maelstream_engine.models.profile import Profile


class Stream(TimestampMixin, Base):
    """Un directo grabado o un VOD descargado."""

    __tablename__ = "streams"
    __table_args__ = (Index("ix_streams_profile_status", "profile_id", "status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"))
    channel_id: Mapped[int | None] = mapped_column(ForeignKey("channels.id", ondelete="SET NULL"))
    source: Mapped[StreamSource] = mapped_column(enum_column(StreamSource))
    source_url: Mapped[str | None] = mapped_column(String(1000))
    title: Mapped[str | None] = mapped_column(String(300))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_s: Mapped[float | None]
    status: Mapped[StreamStatus] = mapped_column(
        enum_column(StreamStatus), default=StreamStatus.PENDING
    )
    raw_path: Mapped[str | None] = mapped_column(String(1000))
    error: Mapped[str | None] = mapped_column(Text)

    profile: Mapped[Profile] = relationship(back_populates="streams")
    channel: Mapped[Channel | None] = relationship(back_populates="streams")
    chat_messages: Mapped[list[ChatMessage]] = relationship(
        back_populates="stream", cascade="all, delete-orphan", passive_deletes=True
    )
    clips: Mapped[list[Clip]] = relationship(
        back_populates="stream", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<Stream id={self.id} {self.source} status={self.status}>"
