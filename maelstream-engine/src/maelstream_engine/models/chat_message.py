from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maelstream_engine.models.base import Base, enum_column
from maelstream_engine.models.enums import ChatKind

if TYPE_CHECKING:
    from maelstream_engine.models.stream import Stream


class ChatMessage(Base):
    """Mensaje o evento del chat, con su segundo respecto al inicio del stream."""

    __tablename__ = "chat_messages"
    __table_args__ = (Index("ix_chat_messages_stream_t", "stream_id", "t_s"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    stream_id: Mapped[int] = mapped_column(ForeignKey("streams.id", ondelete="CASCADE"))
    t_s: Mapped[float]
    author: Mapped[str | None] = mapped_column(String(100))
    text: Mapped[str] = mapped_column(Text, default="")
    kind: Mapped[ChatKind] = mapped_column(enum_column(ChatKind), default=ChatKind.MESSAGE)

    stream: Mapped[Stream] = relationship(back_populates="chat_messages")
