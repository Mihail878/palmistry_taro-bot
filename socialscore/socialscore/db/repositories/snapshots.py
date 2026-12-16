from __future__ import annotations

from datetime import datetime, timedelta

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.db.base import utcnow
from socialscore.db.models import ChannelSnapshot


class SnapshotRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(
        self,
        account_id: int,
        *,
        subscribers: int | None,
        posts_total: int = 0,
        reactions_total: int = 0,
        taken_at: datetime | None = None,
        extra: dict | None = None,
    ) -> ChannelSnapshot:
        snapshot = ChannelSnapshot(
            account_id=account_id,
            subscribers=subscribers,
            posts_total=posts_total,
            reactions_total=reactions_total,
            taken_at=taken_at or utcnow(),
            extra=extra,
        )
        self.session.add(snapshot)
        await self.session.flush()
        return snapshot

    async def latest(self, account_id: int) -> ChannelSnapshot | None:
        return await self.session.scalar(
            sa.select(ChannelSnapshot)
            .where(ChannelSnapshot.account_id == account_id)
            .order_by(ChannelSnapshot.taken_at.desc())
            .limit(1)
        )

    async def series(
        self, account_id: int, *, days: int, now: datetime | None = None
    ) -> list[ChannelSnapshot]:
        """Срезы за последние ``days`` дней, по возрастанию времени."""
        since = (now or utcnow()) - timedelta(days=days)
        result = await self.session.scalars(
            sa.select(ChannelSnapshot)
            .where(
                ChannelSnapshot.account_id == account_id,
                ChannelSnapshot.taken_at >= since,
            )
            .order_by(ChannelSnapshot.taken_at)
        )
        return list(result)

    async def first_at_or_before(
        self, account_id: int, moment: datetime
    ) -> ChannelSnapshot | None:
        """Ближайший срез не позже момента — база для расчёта прироста."""
        return await self.session.scalar(
            sa.select(ChannelSnapshot)
            .where(
                ChannelSnapshot.account_id == account_id,
                ChannelSnapshot.taken_at <= moment,
            )
            .order_by(ChannelSnapshot.taken_at.desc())
            .limit(1)
        )

    async def count(self, account_id: int) -> int:
        return int(
            await self.session.scalar(
                sa.select(sa.func.count())
                .select_from(ChannelSnapshot)
                .where(ChannelSnapshot.account_id == account_id)
            )
            or 0
        )

    async def purge_older_than(self, days: int) -> int:
        """Чистка по retention. 0 дней = не чистить."""
        if days <= 0:
            return 0
        cutoff = utcnow() - timedelta(days=days)
        result = await self.session.execute(
            sa.delete(ChannelSnapshot).where(ChannelSnapshot.taken_at < cutoff)
        )
        return int(result.rowcount or 0)
