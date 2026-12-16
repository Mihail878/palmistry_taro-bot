"""Движок рейтинга.

Правила, которые жёстко зашиты в движок:

1. За метрику, которую не удалось измерить, баллы не начисляются.
2. Такая метрика не исключается из знаменателя — иначе неполные данные
   давали бы завышенную оценку. Вместо этого рядом считается
   ``max_possible``: потолок при текущем наборе данных.
3. В состав рейтинга входят только метрики, которые в принципе
   доступны через официальный API. Просмотры и пересылки в формулу
   не входят — их нечем измерить, и штрафовать за это нельзя.
4. Каждый вклад виден в ``breakdown``: оценка объяснима.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from socialscore.core.capabilities import Availability
from socialscore.ratings.tiers import MAX_SCORE, Tier, tier_for


@dataclass(frozen=True, slots=True)
class Component:
    """Компонента рейтинга."""

    key: str
    weight: int
    scorer: Callable[[Any], float | None]
    """Возвращает 0.0–1.0 либо None, если данных нет."""


@dataclass(frozen=True, slots=True)
class ComponentResult:
    key: str
    weight: int
    normalized: float | None
    points: float
    available: bool

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "weight": self.weight,
            "normalized": self.normalized,
            "points": round(self.points, 2),
            "available": self.available,
        }


@dataclass(frozen=True, slots=True)
class RatingResult:
    score: int
    tier: Tier
    data_quality: float
    max_possible: int
    components: list[ComponentResult] = field(default_factory=list)

    @property
    def is_preliminary(self) -> bool:
        """Меньше 60 % метрик измерено — показываем как предварительный."""
        return self.data_quality < 0.6

    def breakdown(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "tier": self.tier.key,
            "data_quality": round(self.data_quality, 3),
            "max_possible": self.max_possible,
            "preliminary": self.is_preliminary,
            "components": [c.as_dict() for c in self.components],
        }

    def missing_keys(self) -> tuple[str, ...]:
        return tuple(c.key for c in self.components if not c.available)


def score_components(components: list[Component], payload: Any) -> RatingResult:
    total_weight = sum(c.weight for c in components)
    if total_weight <= 0:  # pragma: no cover - защита от пустой конфигурации
        return RatingResult(0, tier_for(0), 0.0, 0, [])

    results: list[ComponentResult] = []
    earned = 0.0
    available_weight = 0

    for component in components:
        raw = component.scorer(payload)
        if raw is None:
            results.append(ComponentResult(component.key, component.weight, None, 0.0, False))
            continue
        normalized = max(0.0, min(1.0, float(raw)))
        points = normalized * component.weight
        earned += points
        available_weight += component.weight
        results.append(
            ComponentResult(component.key, component.weight, normalized, points, True)
        )

    score = round(earned / total_weight * MAX_SCORE)
    max_possible = round(available_weight / total_weight * MAX_SCORE)
    data_quality = available_weight / total_weight

    return RatingResult(
        score=int(score),
        tier=tier_for(int(score)),
        data_quality=data_quality,
        max_possible=int(max_possible),
        components=results,
    )


def availability_of(result: RatingResult) -> Availability:
    """Статус рейтинга для интерфейса."""
    return Availability.COLLECTING if result.is_preliminary else Availability.AVAILABLE
