from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from socialscore.db.base import Base, BigInt, JSONType, UtcDateTime, utcnow

if TYPE_CHECKING:
    from socialscore.db.models.account import ConnectedAccount


class Post(Base):
    """Публикация канала.

    Bot API не даёт читать историю канала: бот видит только те посты,
    которые вышли после его добавления администратором.
    """

    __tablename__ = "posts"
    __table_args__ = (
        sa.UniqueConstraint("account_id", "message_id", name="account_message"),
        sa.Index("ix_posts_account_published", "account_id", "published_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(
        sa.ForeignKey("connected_accounts.id", ondelete="CASCADE"), nullable=False
    )
    message_id: Mapped[int] = mapped_column(BigInt, nullable=False)
    published_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)

    text_preview: Mapped[str | None] = mapped_column(sa.String(300))
    content_type: Mapped[str] = mapped_column(sa.String(32), default="text", nullable=False)
    has_media: Mapped[bool] = mapped_column(sa.Boolean(), default=False, nullable=False)
    media_group_id: Mapped[str | None] = mapped_column(sa.String(64))
    link: Mapped[str | None] = mapped_column(sa.String(255))

    reactions_total: Mapped[int] = mapped_column(sa.Integer(), default=0, nullable=False)
    reactions_breakdown: Mapped[dict | None] = mapped_column(JSONType)
    """{"👍": 10, "❤": 3} — из апдейтов message_reaction_count."""

    is_forwarded_in: Mapped[bool] = mapped_column(sa.Boolean(), default=False, nullable=False)
    """Пост сам является пересылкой из другого чата."""

    account: Mapped[ConnectedAccount] = relationship(back_populates="posts")
    metrics: Mapped[list[PostMetric]] = relationship(
        back_populates="post", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Post acc={self.account_id} msg={self.message_id}>"


class PostMetric(Base):
    """История изменения метрик поста (реакции набираются со временем)."""

    __tablename__ = "post_metrics"
    __table_args__ = (sa.Index("ix_post_metrics_post_measured", "post_id", "measured_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    post_id: Mapped[int] = mapped_column(
        sa.ForeignKey("posts.id", ondelete="CASCADE"), nullable=False
    )
    measured_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=utcnow, nullable=False
    )
    reactions_total: Mapped[int] = mapped_column(sa.Integer(), default=0, nullable=False)
    reactions_breakdown: Mapped[dict | None] = mapped_column(JSONType)

    post: Mapped[Post] = relationship(back_populates="metrics")
