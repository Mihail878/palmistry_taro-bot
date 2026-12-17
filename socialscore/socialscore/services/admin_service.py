"""Сводка по инсталляции для владельца бота.

Только агрегаты: сколько пользователей, каналов, снимков. Ни одного
чужого имени, текста поста или ссылки — владелец бота не получает доступ
к данным пользователей, только к размеру нагрузки.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.db.base import utcnow
from socialscore.db.models import (
    ChannelSnapshot,
    ConnectedAccount,
    Notification,
    Plan,
    Post,
    Subscription,
    SubscriptionStatus,
    User,
)


@dataclass(frozen=True, slots=True)
class AdminStats:
    users: int
    users_active_24h: int
    users_blocked: int
    channels: int
    channels_active: int
    snapshots: int
    snapshots_24h: int
    posts: int
    pro_subscriptions: int
    alerts_24h: int
    oldest_snapshot_at: datetime | None


class AdminService:
    """Считает агрегаты одним проходом по таблицам."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _count(self, model: type, *where: sa.ColumnElement[bool]) -> int:
        stmt = sa.select(sa.func.count()).select_from(model)
        if where:
            stmt = stmt.where(*where)
        return int(await self.session.scalar(stmt) or 0)

    async def collect(self, *, now: datetime | None = None) -> AdminStats:
        now = now or utcnow()
        day_ago = now - timedelta(hours=24)

        oldest = await self.session.scalar(
            sa.select(sa.func.min(ChannelSnapshot.taken_at))
        )
        return AdminStats(
            users=await self._count(User),
            users_active_24h=await self._count(User, User.last_seen_at >= day_ago),
            users_blocked=await self._count(User, User.is_blocked.is_(True)),
            channels=await self._count(ConnectedAccount),
            channels_active=await self._count(
                ConnectedAccount, ConnectedAccount.is_active.is_(True)
            ),
            snapshots=await self._count(ChannelSnapshot),
            snapshots_24h=await self._count(
                ChannelSnapshot, ChannelSnapshot.taken_at >= day_ago
            ),
            posts=await self._count(Post),
            pro_subscriptions=await self._count(
                Subscription,
                Subscription.plan == Plan.PRO,
                Subscription.status == SubscriptionStatus.ACTIVE,
            ),
            alerts_24h=await self._count(Notification, Notification.sent_at >= day_ago),
            oldest_snapshot_at=oldest,
        )


__all__ = ["AdminService", "AdminStats"]
