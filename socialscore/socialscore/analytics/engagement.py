"""Вовлечённость.

Классический ERR считают как «реакции + комментарии + репосты» к охвату.
Охвата (просмотров) Bot API не отдаёт, поэтому мы считаем честную
прокси-метрику — реакции на подписчика — и прямо называем её так,
не выдавая за ERR по просмотрам.
"""

from __future__ import annotations

from dataclasses import dataclass

from socialscore.analytics.measurement import Measurement, absent, measured
from socialscore.core.capabilities import Availability


@dataclass(frozen=True, slots=True)
class EngagementStats:
    posts: int
    reactions_total: int
    avg_reactions_per_post: Measurement
    reactions_per_1k_subscribers: Measurement
    engagement_rate_percent: Measurement
    """Реакции / подписчики × 100. Не ERR по просмотрам — просмотров нет."""

    views_based_err: Measurement
    """Всегда отсутствует в этой сборке: нет источника просмотров."""


def compute_engagement(
    *,
    posts: int,
    reactions_total: int,
    subscribers: int | None,
) -> EngagementStats:
    if posts <= 0:
        no_posts = absent(Availability.COLLECTING, "note.posts_since_connect", posts=0)
        avg = no_posts
        er = no_posts
        per_1k = no_posts
    else:
        avg = measured(round(reactions_total / posts, 2))
        if subscribers and subscribers > 0:
            er = measured(round(reactions_total / posts / subscribers * 100.0, 3))
            per_1k = measured(round(reactions_total / posts / subscribers * 1000.0, 2))
        else:
            er = absent(Availability.UNAVAILABLE_API, "note.subscribers_unknown")
            per_1k = er

    return EngagementStats(
        posts=posts,
        reactions_total=reactions_total,
        avg_reactions_per_post=avg,
        reactions_per_1k_subscribers=per_1k,
        engagement_rate_percent=er,
        views_based_err=absent(Availability.UNAVAILABLE_API, "note.views_unavailable"),
    )
