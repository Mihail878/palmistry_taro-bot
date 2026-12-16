from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from socialscore.db.base import Base, JSONType, TimestampMixin, UtcDateTime, pg_enum

if TYPE_CHECKING:
    from socialscore.db.models.user import User


class Plan(StrEnum):
    FREE = "free"
    PRO = "pro"


class SubscriptionStatus(StrEnum):
    ACTIVE = "active"
    EXPIRED = "expired"
    CANCELLED = "cancelled"
    PENDING = "pending"


class Subscription(TimestampMixin, Base):
    """Подписка пользователя.

    Реальные платежи включаются только через PAYMENTS_PROVIDER.
    По умолчанию приём денег выключен, запись служит учётом прав доступа.
    """

    __tablename__ = "subscriptions"
    __table_args__ = (sa.Index("ix_subscriptions_user_status", "user_id", "status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    plan: Mapped[Plan] = mapped_column(pg_enum(Plan, "plan"), nullable=False)
    status: Mapped[SubscriptionStatus] = mapped_column(
        pg_enum(SubscriptionStatus, "subscription_status"),
        default=SubscriptionStatus.ACTIVE,
        nullable=False,
    )

    starts_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    expires_at: Mapped[datetime | None] = mapped_column(UtcDateTime)

    provider: Mapped[str | None] = mapped_column(sa.String(32))
    external_payment_id: Mapped[str | None] = mapped_column(sa.String(128), unique=True)
    amount: Mapped[int | None] = mapped_column(sa.Integer())
    currency: Mapped[str | None] = mapped_column(sa.String(8))
    payload: Mapped[dict | None] = mapped_column(JSONType)

    user: Mapped[User] = relationship(back_populates="subscriptions")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Subscription user={self.user_id} {self.plan}/{self.status}>"
