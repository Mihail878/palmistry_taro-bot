from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.db.models import Platform, Rating, RatingScope


class RatingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(
        self,
        *,
        scope: RatingScope,
        subject_id: int,
        score: int,
        tier: str,
        data_quality: float,
        breakdown: dict,
        account_id: int | None = None,
        platform: Platform = Platform.TELEGRAM,
    ) -> Rating:
        rating = Rating(
            scope=scope,
            platform=platform,
            subject_id=subject_id,
            account_id=account_id,
            score=score,
            tier=tier,
            data_quality=data_quality,
            breakdown=breakdown,
        )
        self.session.add(rating)
        await self.session.flush()
        return rating

    async def latest(self, scope: RatingScope, subject_id: int) -> Rating | None:
        return await self.session.scalar(
            sa.select(Rating)
            .where(Rating.scope == scope, Rating.subject_id == subject_id)
            .order_by(Rating.computed_at.desc())
            .limit(1)
        )

    async def history(
        self, scope: RatingScope, subject_id: int, *, limit: int = 30
    ) -> list[Rating]:
        result = await self.session.scalars(
            sa.select(Rating)
            .where(Rating.scope == scope, Rating.subject_id == subject_id)
            .order_by(Rating.computed_at.desc())
            .limit(limit)
        )
        return list(reversed(list(result)))
