"""Уровни SocialScore: 0–1000."""

from __future__ import annotations

from dataclasses import dataclass

MIN_SCORE = 0
MAX_SCORE = 1000


@dataclass(frozen=True, slots=True)
class Tier:
    key: str
    title: str
    low: int
    high: int
    emoji: str

    def contains(self, score: int) -> bool:
        return self.low <= score <= self.high


TIERS: tuple[Tier, ...] = (
    Tier("beginner", "Beginner", 0, 199, "🌱"),
    Tier("amateur", "Amateur", 200, 399, "🔹"),
    Tier("advanced", "Advanced", 400, 599, "🔷"),
    Tier("pro", "Pro", 600, 799, "💠"),
    Tier("elite", "Elite", 800, 949, "👑"),
    Tier("legend", "Legend", 950, 1000, "🏆"),
)


def tier_for(score: int) -> Tier:
    bounded = max(MIN_SCORE, min(MAX_SCORE, int(score)))
    for tier in TIERS:
        if tier.contains(bounded):
            return tier
    return TIERS[-1]  # pragma: no cover


def next_tier(score: int) -> Tier | None:
    current = tier_for(score)
    index = TIERS.index(current)
    return TIERS[index + 1] if index + 1 < len(TIERS) else None
