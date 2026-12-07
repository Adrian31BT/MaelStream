from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from maelstream_engine.models.base import Base, enum_column, utcnow
from maelstream_engine.models.enums import JobStatus, JobType


class Job(Base):
    """Tarea en segundo plano y su progreso (lo que la UI muestra en tiempo real)."""

    __tablename__ = "jobs"
    __table_args__ = (Index("ix_jobs_status_created", "status", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int | None] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"))
    type: Mapped[JobType] = mapped_column(enum_column(JobType))
    # Id del objeto sobre el que trabaja (stream, clip o publicación, según el tipo).
    ref_id: Mapped[int | None]
    status: Mapped[JobStatus] = mapped_column(enum_column(JobStatus), default=JobStatus.QUEUED)
    progress: Mapped[int] = mapped_column(default=0)  # 0–100
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
