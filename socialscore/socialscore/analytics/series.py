"""Подготовка рядов для графиков."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from itertools import pairwise

from socialscore.db.models import ChannelSnapshot


@dataclass(frozen=True, slots=True)
class DailyPoint:
    day: date
    value: int


def build_daily_series(
    snapshots: list[ChannelSnapshot], *, aggregate: str = "last"
) -> list[DailyPoint]:
    """Сводит срезы к одному значению на день.

    ``last`` — последнее известное значение за день (подписчики),
    ``max`` — максимум за день.
    Дни без срезов не придумываются и не интерполируются: их просто нет.
    """
    buckets: dict[date, list[tuple[datetime, int]]] = {}
    for snapshot in snapshots:
        if snapshot.subscribers is None:
            continue
        day = snapshot.taken_at.date()
        buckets.setdefault(day, []).append((snapshot.taken_at, int(snapshot.subscribers)))

    points: list[DailyPoint] = []
    for day in sorted(buckets):
        values = sorted(buckets[day])
        value = max(v for _, v in values) if aggregate == "max" else values[-1][1]
        points.append(DailyPoint(day=day, value=value))
    return points


def deltas(points: list[DailyPoint]) -> list[DailyPoint]:
    """Переводит ряд значений в ряд приростов (день к дню)."""
    result: list[DailyPoint] = []
    for previous, current in pairwise(points):
        result.append(DailyPoint(day=current.day, value=current.value - previous.value))
    return result
