from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.db.models import ProfileSnapshot


class ProfileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, snapshot: ProfileSnapshot) -> ProfileSnapshot:
        self.session.add(snapshot)
        await self.session.flush()
        return snapshot

    async def latest(self, telegram_id: int) -> ProfileSnapshot | None:
        return await self.session.scalar(
            sa.select(ProfileSnapshot)
            .where(ProfileSnapshot.telegram_id == telegram_id)
            .order_by(ProfileSnapshot.taken_at.desc())
            .limit(1)
        )

    async def history(self, telegram_id: int, *, limit: int = 20) -> list[ProfileSnapshot]:
        rows = await self.session.scalars(
            sa.select(ProfileSnapshot)
            .where(ProfileSnapshot.telegram_id == telegram_id)
            .order_by(ProfileSnapshot.taken_at.desc())
            .limit(limit)
        )
        return list(reversed(list(rows)))
