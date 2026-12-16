from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from socialscore.db.base import Base, BigInt, JSONType, TimestampMixin, UtcDateTime, pg_enum

if TYPE_CHECKING:
    from socialscore.db.models.post import Post
    from socialscore.db.models.statistics import ChannelSnapshot
    from socialscore.db.models.user import User


class Platform(StrEnum):
    """Платформы. Instagram зарезервирован под следующий этап."""

    TELEGRAM = "telegram"
    INSTAGRAM = "instagram"


class AccountKind(StrEnum):
    CHANNEL = "channel"
    GROUP = "group"
    PROFILE = "profile"


class ConnectedAccount(TimestampMixin, Base):
    """Подключённый аккаунт: канал, группа или профиль.

    Таблица общая для всех платформ — чтобы подключение Instagram
    не требовало новой схемы.
    """

    __tablename__ = "connected_accounts"
    __table_args__ = (
        sa.UniqueConstraint("user_id", "platform", "external_id", name="user_platform_external"),
        sa.Index("ix_connected_accounts_platform_external", "platform", "external_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[Platform] = mapped_column(
        pg_enum(Platform, "platform"), nullable=False
    )
    kind: Mapped[AccountKind] = mapped_column(
        pg_enum(AccountKind, "account_kind"),
        default=AccountKind.CHANNEL,
        nullable=False,
    )

    external_id: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    """Строкой: chat_id Telegram или ig_user_id. Единый формат для всех платформ."""

    username: Mapped[str | None] = mapped_column(sa.String(64))
    title: Mapped[str | None] = mapped_column(sa.String(255))
    description: Mapped[str | None] = mapped_column(sa.Text())
    invite_link: Mapped[str | None] = mapped_column(sa.String(255))

    is_active: Mapped[bool] = mapped_column(sa.Boolean(), default=True, nullable=False)
    bot_is_admin: Mapped[bool] = mapped_column(sa.Boolean(), default=False, nullable=False)
    bot_rights: Mapped[dict | None] = mapped_column(JSONType)
    """Снимок прав бота: can_post_messages, can_change_info и т. д."""

    access_secret: Mapped[str | None] = mapped_column(sa.Text())
    """Зашифрованный токен доступа (для OAuth-платформ). Для Telegram пусто."""

    linked_chat_id: Mapped[int | None] = mapped_column(BigInt)
    connected_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    last_checked_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    last_error: Mapped[str | None] = mapped_column(sa.Text())

    user: Mapped[User] = relationship(back_populates="accounts")
    snapshots: Mapped[list[ChannelSnapshot]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )
    posts: Mapped[list[Post]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )

    @property
    def chat_id(self) -> int:
        """external_id как Telegram chat_id."""
        return int(self.external_id)

    @property
    def public_name(self) -> str:
        return self.title or (f"@{self.username}" if self.username else self.external_id)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<ConnectedAccount {self.platform}:{self.external_id}>"
