"""Прирост подписчиков по собственным срезам."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from socialscore.analytics.measurement import Measurement, absent, measured
from socialscore.core.capabilities import Availability
from socialscore.db.models import ChannelSnapshot


@dataclass(frozen=True, slots=True)
class GrowthStats:
    """Прирост за период."""

    period_days: int
    absolute: Measurement
    percent: Measurement
    per_day: Measurement
    baseline_at: datetime | None = None
    baseline_value: int | None = None
    current_value: int | None = None


def compute_growth(
    snapshots: list[ChannelSnapshot],
    *,
    period_days: int,
    now: datetime | None = None,
) -> GrowthStats:
    """Считает прирост между самым ранним срезом в окне и последним.

    Если срезов меньше двух — возвращает «накапливаем историю»,
    а не ноль: ноль означал бы «роста не было», и это была бы ложь.
    """
    usable = [s for s in snapshots if s.subscribers is not None]
    if len(usable) < 2:
        reason = absent(
            Availability.COLLECTING,
            "note.growth_needs_history",
            points=len(usable),
            needed=2,
        )
        return GrowthStats(
            period_days=period_days,
            absolute=reason,
            percent=reason,
            per_day=reason,
            current_value=usable[-1].subscribers if usable else None,
        )

    reference = now or usable[-1].taken_at
    window_start = reference - timedelta(days=period_days)
    in_window = [s for s in usable if s.taken_at >= window_start]
    baseline = in_window[0] if in_window else usable[0]
    current = usable[-1]

    if baseline is current:
        reason = absent(
            Availability.COLLECTING,
            "note.growth_needs_history",
            points=1,
            needed=2,
        )
        return GrowthStats(
            period_days=period_days,
            absolute=reason,
            percent=reason,
            per_day=reason,
            baseline_at=baseline.taken_at,
            baseline_value=baseline.subscribers,
            current_value=current.subscribers,
        )

    start_value = int(baseline.subscribers or 0)
    end_value = int(current.subscribers or 0)
    delta = end_value - start_value

    span_days = max(
        (current.taken_at - baseline.taken_at).total_seconds() / 86400.0, 1e-9
    )
    percent = (delta / start_value * 100.0) if start_value > 0 else None

    return GrowthStats(
        period_days=period_days,
        absolute=measured(delta, span_days=round(span_days, 2)),
        percent=(
            measured(round(percent, 2))
            if percent is not None
            else absent(Availability.COLLECTING, "note.growth_zero_baseline")
        ),
        per_day=measured(round(delta / span_days, 2)),
        baseline_at=baseline.taken_at,
        baseline_value=start_value,
        current_value=end_value,
    )
