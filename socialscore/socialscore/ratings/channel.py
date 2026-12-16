"""Рейтинг канала.

В формулу входят только метрики, доступные через Bot API боту-админу.
Просмотры и пересылки не участвуют: их нечем измерить, и канал
не должен терять баллы из-за ограничения платформы.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from socialscore.analytics.engagement import EngagementStats
from socialscore.analytics.growth import GrowthStats
from socialscore.integrations.base import ChannelProfile
from socialscore.ratings.engine import Component, RatingResult, score_components


@dataclass(frozen=True, slots=True)
class ChannelRatingInput:
    profile: ChannelProfile
    growth_30d: GrowthStats
    engagement: EngagementStats
    posts_30d: int
    active_days_30d: int
    history_days: int
    """Сколько дней мы уже наблюдаем канал."""


def _audience(data: ChannelRatingInput) -> float | None:
    """Размер аудитории по логарифмической шкале: 100 → 0, 1 000 000 → 1."""
    subscribers = data.profile.subscribers
    if subscribers is None:
        return None
    if subscribers <= 0:
        return 0.0
    low, high = math.log10(100), math.log10(1_000_000)
    value = (math.log10(max(subscribers, 1)) - low) / (high - low)
    return max(0.0, min(1.0, value))


def _growth(data: ChannelRatingInput) -> float | None:
    """Прирост за 30 дней: 0 % → 0.2, +10 % → 1.0, отрицательный → ниже."""
    percent = data.growth_30d.percent
    if not percent.is_present:
        return None
    value = float(percent.value)
    if value <= -10:
        return 0.0
    if value >= 10:
        return 1.0
    # -10 % → 0.0, 0 % → 0.2, +10 % → 1.0
    if value < 0:
        return 0.2 * (value + 10) / 10
    return 0.2 + 0.8 * (value / 10)


def _consistency(data: ChannelRatingInput) -> float | None:
    """Регулярность: доля дней с публикациями за наблюдаемый период."""
    if data.history_days < 1 or data.posts_30d == 0:
        return None
    window = min(data.history_days, 30)
    if window < 3:
        # Слишком короткая история, чтобы судить о регулярности.
        return None
    return max(0.0, min(1.0, data.active_days_30d / window))


def _engagement(data: ChannelRatingInput) -> float | None:
    """Реакции на подписчика: 0 % → 0, 2 % и выше → 1."""
    rate = data.engagement.engagement_rate_percent
    if not rate.is_present:
        return None
    return max(0.0, min(1.0, float(rate.value) / 2.0))


def _presentation(data: ChannelRatingInput) -> float | None:
    """Оформление канала — всё проверяется по ответу getChat."""
    profile = data.profile
    checks = [
        bool(profile.title),
        bool(profile.username),
        bool(profile.description and len(profile.description) >= 20),
        profile.has_photo,
        bool(profile.available_reactions) or (profile.max_reaction_count or 0) > 0,
    ]
    return sum(checks) / len(checks)


CHANNEL_COMPONENTS: list[Component] = [
    Component("audience", 25, _audience),
    Component("growth", 20, _growth),
    Component("engagement", 25, _engagement),
    Component("consistency", 15, _consistency),
    Component("presentation", 15, _presentation),
]


def score_channel(data: ChannelRatingInput) -> RatingResult:
    return score_components(CHANNEL_COMPONENTS, data)
