from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.db.models import ComparisonHistory


class ComparisonRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(
        self,
        *,
        user_id: int,
        left_account_id: int | None,
        right_account_id: int | None,
        left_label: str,
        right_label: str,
        winner_account_id: int | None,
        result: dict,
    ) -> ComparisonHistory:
        record = ComparisonHistory(
            user_id=user_id,
            left_account_id=left_account_id,
            right_account_id=right_account_id,
            left_label=left_label,
            right_label=right_label,
            winner_account_id=winner_account_id,
            result=result,
        )
        self.session.add(record)
        await self.session.flush()
        return record

    async def recent(self, user_id: int, *, limit: int = 10) -> list[ComparisonHistory]:
        rows = await self.session.scalars(
            sa.select(ComparisonHistory)
            .where(ComparisonHistory.user_id == user_id)
            .order_by(ComparisonHistory.created_at.desc())
            .limit(limit)
        )
        return list(rows)
