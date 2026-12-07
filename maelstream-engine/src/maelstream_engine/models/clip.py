from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maelstream_engine.models.base import Base, TimestampMixin, enum_column
from maelstream_engine.models.enums import ClipStatus, Layout

if TYPE_CHECKING:
    from maelstream_engine.models.publication import Publication
    from maelstream_engine.models.stream import Stream


class Clip(TimestampMixin, Base):
    """Fragmento de un stream: primero propuesto, luego aprobado y renderizado."""

    __tablename__ = "clips"
    __table_args__ = (
        CheckConstraint("end_s > start_s", name="end_after_start"),
        Index("ix_clips_profile_status", "profile_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # profile_id repetido a propósito: permite listar los clips de un perfil sin JOIN.
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"))
    stream_id: Mapped[int] = mapped_column(ForeignKey("streams.id", ondelete="CASCADE"))
    start_s: Mapped[float]
    end_s: Mapped[float]
    score: Mapped[float | None]
    kind: Mapped[str | None] = mapped_column(String(40))  # "funny", "fail", "hype"...
    title: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    hashtags: Mapped[list[str]] = mapped_column(JSON, default=list)
    transcript: Mapped[str | None] = mapped_column(Text)
    layout: Mapped[Layout] = mapped_column(enum_column(Layout), default=Layout.FACECAM_TOP)
    status: Mapped[ClipStatus] = mapped_column(enum_column(ClipStatus), default=ClipStatus.PROPOSED)
    file_path: Mapped[str | None] = mapped_column(String(1000))
    thumbnail_path: Mapped[str | None] = mapped_column(String(1000))

    stream: Mapped[Stream] = relationship(back_populates="clips")
    publications: Mapped[list[Publication]] = relationship(
        back_populates="clip", cascade="all, delete-orphan", passive_deletes=True
    )

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s

    def __repr__(self) -> str:
        return f"<Clip id={self.id} {self.start_s:.1f}-{self.end_s:.1f}s status={self.status}>"
