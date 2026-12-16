from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from socialscore.db.base import Base, BigInt, JSONType, UtcDateTime, utcnow


class ProfileSnapshot(Base):
    """Срез личного профиля Telegram.

    Хранится только то, что официально отдал Bot API в ответ на обращение
    самого пользователя. Чужие профили по @username не собираются.
    """

    __tablename__ = "profile_snapshots"
    __table_args__ = (
        sa.Index("ix_profile_snapshots_tg_taken", "telegram_id", "taken_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInt, nullable=False)
    requested_by_user_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("users.id", ondelete="SET NULL")
    )
    taken_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=utcnow, nullable=False
    )

    username: Mapped[str | None] = mapped_column(sa.String(64))
    display_name: Mapped[str | None] = mapped_column(sa.String(255))
    is_premium: Mapped[bool | None] = mapped_column(sa.Boolean())
    has_bio: Mapped[bool] = mapped_column(sa.Boolean(), default=False, nullable=False)
    gifts_total: Mapped[int | None] = mapped_column(sa.Integer())
    unique_gifts_total: Mapped[int | None] = mapped_column(sa.Integer())
    telegram_star_rating: Mapped[int | None] = mapped_column(sa.Integer())
    """Официальный ChatFullInfo.rating.rating (траты Stars). Не наш SocialScore."""

    appearance: Mapped[dict | None] = mapped_column(JSONType)
    gifts: Mapped[dict | None] = mapped_column(JSONType)
    raw: Mapped[dict | None] = mapped_column(JSONType)
