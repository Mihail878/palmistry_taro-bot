from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from socialscore.db.base import Base, BigInt, TimestampMixin, UtcDateTime

if TYPE_CHECKING:
    from socialscore.db.models.account import ConnectedAccount
    from socialscore.db.models.subscription import Subscription


class User(TimestampMixin, Base):
    """Пользователь бота.

    Пароли не хранятся: Telegram сам аутентифицирует пользователя.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInt, unique=True, index=True, nullable=False)
    username: Mapped[str | None] = mapped_column(sa.String(64))
    first_name: Mapped[str | None] = mapped_column(sa.String(128))
    last_name: Mapped[str | None] = mapped_column(sa.String(128))
    locale: Mapped[str] = mapped_column(sa.String(2), default="ru", nullable=False)
    is_premium: Mapped[bool | None] = mapped_column(sa.Boolean())
    is_blocked: Mapped[bool] = mapped_column(sa.Boolean(), default=False, nullable=False)
    notifications_enabled: Mapped[bool] = mapped_column(
        sa.Boolean(), default=True, nullable=False
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(UtcDateTime)

    accounts: Mapped[list[ConnectedAccount]] = relationship(
        back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )
    subscriptions: Mapped[list[Subscription]] = relationship(
        back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )

    @property
    def display_name(self) -> str:
        if self.username:
            return f"@{self.username}"
        parts = [p for p in (self.first_name, self.last_name) if p]
        return " ".join(parts) or f"id{self.telegram_id}"

    def __repr__(self) -> str:  # pragma: no cover
        return f"<User id={self.id} tg={self.telegram_id}>"
