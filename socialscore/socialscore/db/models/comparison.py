from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from socialscore.db.base import Base, BigInt, JSONType, UtcDateTime, utcnow


class ComparisonHistory(Base):
    """Сохранённые сравнения — чтобы можно было повторить и увидеть прошлый результат."""

    __tablename__ = "comparison_history"
    __table_args__ = (sa.Index("ix_comparison_history_user_created", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    left_account_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("connected_accounts.id", ondelete="SET NULL")
    )
    right_account_id: Mapped[int | None] = mapped_column(
        sa.ForeignKey("connected_accounts.id", ondelete="SET NULL")
    )
    left_label: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    right_label: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    winner_account_id: Mapped[int | None] = mapped_column(BigInt)
    result: Mapped[dict | None] = mapped_column(JSONType)
    created_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=utcnow, nullable=False
    )
