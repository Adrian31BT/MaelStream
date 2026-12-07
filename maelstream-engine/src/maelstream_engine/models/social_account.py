from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maelstream_engine.models.base import Base, TimestampMixin, enum_column
from maelstream_engine.models.enums import AccountStatus, Network

if TYPE_CHECKING:
    from maelstream_engine.models.profile import Profile
    from maelstream_engine.models.publication import Publication


class SocialAccount(TimestampMixin, Base):
    """Cuenta de red social conectada (destino de las publicaciones).

    El token OAuth NO se guarda aquí: ``token_ref`` apunta a la entrada en keyring.
    """

    __tablename__ = "social_accounts"
    __table_args__ = (UniqueConstraint("profile_id", "network", "external_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"))
    network: Mapped[Network] = mapped_column(enum_column(Network))
    account_name: Mapped[str] = mapped_column(String(150))
    external_id: Mapped[str] = mapped_column(String(100))
    token_ref: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[AccountStatus] = mapped_column(
        enum_column(AccountStatus), default=AccountStatus.CONNECTED
    )
    connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    profile: Mapped[Profile] = relationship(back_populates="social_accounts")
    publications: Mapped[list[Publication]] = relationship(
        back_populates="social_account", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<SocialAccount id={self.id} {self.network}:{self.account_name}>"
