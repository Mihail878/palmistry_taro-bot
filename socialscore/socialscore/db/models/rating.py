from __future__ import annotations

from datetime import datetime
from enum import StrEnum

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from socialscore.db.base import Base, BigInt, JSONType, UtcDateTime, pg_enum, utcnow
from socialscore.db.models.account import Platform


class RatingScope(StrEnum):
    CHANNEL = "channel"
    PROFILE = "profile"


class Rating(Base):
    """Рассчитанный SocialScore.

    Это собственная оценка сервиса, а не официальный рейтинг Telegram.
    Официальный ``ChatFullInfo.rating`` хранится отдельно, в снимке профиля.
    """

    __tablename__ = "ratings"
    __table_args__ = (
        sa.Index("ix_ratings_scope_subject_computed", "scope", "subject_id", "computed_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    scope: Mapped[RatingScope] = mapped_column(
        pg_enum(RatingScope, "rating_scope"), nullable=False
    )
    platform: Mapped[Platform] = mapped_column(
        pg_enum(Platform, "platform"), default=Platform.TELEGRAM, nullable=False
    )

    subject_id: Mapped[int] = mapped_column(BigInt, nullable=False)
    """connected_accounts.id для канала, telegram_id для профиля."""

    account_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("connected_accounts.id", ondelete="CASCADE")
    )

    score: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    tier: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    data_quality: Mapped[float] = mapped_column(sa.Float(), default=0.0, nullable=False)
    """Доля метрик, которые удалось измерить: 0.0–1.0."""

    breakdown: Mapped[dict | None] = mapped_column(JSONType)
    """Вклад каждой компоненты — чтобы оценка была объяснимой."""

    computed_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=utcnow, nullable=False
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Rating {self.scope}:{self.subject_id} {self.score} {self.tier}>"
