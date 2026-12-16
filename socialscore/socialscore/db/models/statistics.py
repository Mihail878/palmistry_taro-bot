from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from socialscore.db.base import Base, JSONType, UtcDateTime, utcnow

if TYPE_CHECKING:
    from socialscore.db.models.account import ConnectedAccount


class ChannelSnapshot(Base):
    """Срез состояния канала в момент времени.

    Это единственный источник динамики: Bot API не хранит историю,
    поэтому прирост считается по нашим собственным срезам.
    """

    __tablename__ = "channel_statistics"
    __table_args__ = (
        sa.Index("ix_channel_statistics_account_taken", "account_id", "taken_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(
        sa.ForeignKey("connected_accounts.id", ondelete="CASCADE"), nullable=False
    )
    taken_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=utcnow, nullable=False
    )

    subscribers: Mapped[int | None] = mapped_column(sa.Integer())
    """None, если getChatMemberCount не ответил — не подменяем нулём."""

    posts_total: Mapped[int] = mapped_column(sa.Integer(), default=0, nullable=False)
    """Посты, учтённые ботом (с момента подключения)."""

    reactions_total: Mapped[int] = mapped_column(sa.Integer(), default=0, nullable=False)
    extra: Mapped[dict | None] = mapped_column(JSONType)

    account: Mapped[ConnectedAccount] = relationship(back_populates="snapshots")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<ChannelSnapshot acc={self.account_id} subs={self.subscribers}>"
