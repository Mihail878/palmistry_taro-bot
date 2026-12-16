from __future__ import annotations

from datetime import datetime
from enum import StrEnum

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from socialscore.db.base import Base, JSONType, UtcDateTime, pg_enum, utcnow


class NotificationKind(StrEnum):
    GROWTH_SPIKE = "growth_spike"
    GROWTH_DROP = "growth_drop"
    RATING_CHANGE = "rating_change"
    ADMIN_RIGHTS_LOST = "admin_rights_lost"
    SUBSCRIPTION_EXPIRING = "subscription_expiring"


class Notification(Base):
    """Уведомление о значимом изменении (PRO-функция)."""

    __tablename__ = "notifications"
    __table_args__ = (sa.Index("ix_notifications_user_sent", "user_id", "sent_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    account_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("connected_accounts.id", ondelete="CASCADE")
    )
    kind: Mapped[NotificationKind] = mapped_column(
        pg_enum(NotificationKind, "notification_kind"), nullable=False
    )
    payload: Mapped[dict | None] = mapped_column(JSONType)
    created_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=utcnow, nullable=False
    )
    sent_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
