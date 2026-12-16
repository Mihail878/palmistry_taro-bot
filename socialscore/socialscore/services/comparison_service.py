"""Сравнение двух каналов."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.analytics.measurement import Measurement
from socialscore.db.repositories import ComparisonRepository
from socialscore.services.channel_service import ChannelReport


@dataclass(frozen=True, slots=True)
class ComparisonRow:
    """Строка сравнения. ``None`` в значении — метрика недоступна."""

    key: str
    icon: str
    left: float | None
    right: float | None
    higher_is_better: bool = True
    note_key: str | None = None

    @property
    def winner(self) -> str | None:
        if self.left is None or self.right is None or self.left == self.right:
            return None
        left_wins = self.left > self.right if self.higher_is_better else self.left < self.right
        return "left" if left_wins else "right"


def _value(measurement: Measurement) -> float | None:
    return float(measurement.value) if measurement.is_present else None


class ComparisonService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self.history = ComparisonRepository(session)

    @staticmethod
    def build_rows(left: ChannelReport, right: ChannelReport) -> list[ComparisonRow]:
        return [
            ComparisonRow(
                "subscribers",
                "👥",
                float(left.profile.subscribers) if left.profile.subscribers is not None else None,
                float(right.profile.subscribers) if right.profile.subscribers is not None else None,
            ),
            ComparisonRow(
                "subscriber_growth",
                "📈",
                _value(left.growth_30d.absolute),
                _value(right.growth_30d.absolute),
                note_key="note.growth_needs_history",
            ),
            ComparisonRow(
                "posts",
                "📝",
                float(left.posts_30d),
                float(right.posts_30d),
                note_key="note.posts_since_connect",
            ),
            ComparisonRow(
                "reactions",
                "❤️",
                _value(left.engagement.avg_reactions_per_post),
                _value(right.engagement.avg_reactions_per_post),
                note_key="note.reactions_since_connect",
            ),
            ComparisonRow(
                "engagement",
                "⚡️",
                _value(left.engagement.engagement_rate_percent),
                _value(right.engagement.engagement_rate_percent),
            ),
            ComparisonRow(
                "views",
                "👁",
                None,
                None,
                note_key="note.views_unavailable",
            ),
            ComparisonRow(
                "rating",
                "🏆",
                float(left.rating.score),
                float(right.rating.score),
            ),
        ]

    @staticmethod
    def verdict(rows: list[ComparisonRow]) -> str | None:
        """Победитель определяется по SocialScore — единственной сводной метрике."""
        for row in rows:
            if row.key == "rating":
                return row.winner
        return None

    async def save(
        self,
        *,
        user_id: int,
        left: ChannelReport,
        right: ChannelReport,
        rows: list[ComparisonRow],
    ) -> None:
        winner_side = self.verdict(rows)
        winner_id = (
            left.account.id
            if winner_side == "left"
            else right.account.id
            if winner_side == "right"
            else None
        )
        await self.history.add(
            user_id=user_id,
            left_account_id=left.account.id,
            right_account_id=right.account.id,
            left_label=left.account.public_name,
            right_label=right.account.public_name,
            winner_account_id=winner_id,
            result={
                "rows": [
                    {
                        "key": row.key,
                        "left": row.left,
                        "right": row.right,
                        "available": row.left is not None and row.right is not None,
                    }
                    for row in rows
                ],
                "winner": winner_side,
            },
        )

