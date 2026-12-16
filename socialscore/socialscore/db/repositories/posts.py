from __future__ import annotations

from datetime import date, datetime, timedelta

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.db.base import utcnow
from socialscore.db.models import Post, PostMetric


class PostRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_message(self, account_id: int, message_id: int) -> Post | None:
        return await self.session.scalar(
            sa.select(Post).where(
                Post.account_id == account_id, Post.message_id == message_id
            )
        )

    async def upsert(
        self,
        account_id: int,
        message_id: int,
        *,
        published_at: datetime,
        text_preview: str | None,
        content_type: str,
        has_media: bool,
        media_group_id: str | None = None,
        link: str | None = None,
        is_forwarded_in: bool = False,
    ) -> Post:
        post = await self.get_by_message(account_id, message_id)
        if post is None:
            post = Post(account_id=account_id, message_id=message_id, published_at=published_at)
            self.session.add(post)
        post.text_preview = text_preview
        post.content_type = content_type
        post.has_media = has_media
        post.media_group_id = media_group_id
        post.link = link
        post.is_forwarded_in = is_forwarded_in
        await self.session.flush()
        return post

    async def set_reactions(
        self, post: Post, *, total: int, breakdown: dict[str, int]
    ) -> PostMetric:
        post.reactions_total = total
        post.reactions_breakdown = breakdown
        metric = PostMetric(
            post_id=post.id,
            reactions_total=total,
            reactions_breakdown=breakdown,
            measured_at=utcnow(),
        )
        self.session.add(metric)
        await self.session.flush()
        return metric

    async def recent(
        self, account_id: int, *, days: int | None = None, limit: int = 50
    ) -> list[Post]:
        query = sa.select(Post).where(Post.account_id == account_id)
        if days is not None:
            query = query.where(Post.published_at >= utcnow() - timedelta(days=days))
        result = await self.session.scalars(
            query.order_by(Post.published_at.desc()).limit(limit)
        )
        return list(result)

    async def top_by_reactions(
        self, account_id: int, *, days: int | None = None, limit: int = 5
    ) -> list[Post]:
        query = sa.select(Post).where(
            Post.account_id == account_id, Post.reactions_total > 0
        )
        if days is not None:
            query = query.where(Post.published_at >= utcnow() - timedelta(days=days))
        result = await self.session.scalars(
            query.order_by(Post.reactions_total.desc()).limit(limit)
        )
        return list(result)

    async def count(self, account_id: int, *, days: int | None = None) -> int:
        query = sa.select(sa.func.count()).select_from(Post).where(
            Post.account_id == account_id
        )
        if days is not None:
            query = query.where(Post.published_at >= utcnow() - timedelta(days=days))
        return int(await self.session.scalar(query) or 0)

    async def reactions_sum(self, account_id: int, *, days: int | None = None) -> int:
        query = sa.select(sa.func.coalesce(sa.func.sum(Post.reactions_total), 0)).where(
            Post.account_id == account_id
        )
        if days is not None:
            query = query.where(Post.published_at >= utcnow() - timedelta(days=days))
        return int(await self.session.scalar(query) or 0)

    async def daily_counts(
        self, account_id: int, *, days: int
    ) -> list[tuple[date, int]]:
        """Число постов по дням — для графика активности."""
        since = utcnow() - timedelta(days=days)
        day = sa.func.date(Post.published_at)
        result = await self.session.execute(
            sa.select(day, sa.func.count())
            .where(Post.account_id == account_id, Post.published_at >= since)
            .group_by(day)
            .order_by(day)
        )
        return [(_as_date(row[0]), int(row[1])) for row in result.all()]

    async def daily_reactions(
        self, account_id: int, *, days: int
    ) -> list[tuple[date, int]]:
        """Сумма реакций по дням публикации — для выгрузки отчёта."""
        since = utcnow() - timedelta(days=days)
        day = sa.func.date(Post.published_at)
        result = await self.session.execute(
            sa.select(day, sa.func.coalesce(sa.func.sum(Post.reactions_total), 0))
            .where(Post.account_id == account_id, Post.published_at >= since)
            .group_by(day)
            .order_by(day)
        )
        return [(_as_date(row[0]), int(row[1])) for row in result.all()]


def _as_date(value: object) -> date:
    """SQLite отдаёт результат ``date()`` строкой, PostgreSQL — датой."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
