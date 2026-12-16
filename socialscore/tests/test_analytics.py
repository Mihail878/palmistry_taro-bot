"""Аналитика: прирост, вовлечённость, ряды для графиков."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from socialscore.analytics import compute_engagement, compute_growth
from socialscore.analytics.series import build_daily_series, deltas
from socialscore.charts.renderers import _join, _plain
from socialscore.core.capabilities import Availability
from socialscore.db.models import ChannelSnapshot

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


def snap(days_ago: float, subscribers: int | None) -> ChannelSnapshot:
    return ChannelSnapshot(
        account_id=1,
        subscribers=subscribers,
        taken_at=NOW - timedelta(days=days_ago),
    )


# ── прирост ────────────────────────────────────────────────────────
def test_growth_needs_two_points() -> None:
    result = compute_growth([snap(0, 100)], period_days=30, now=NOW)
    assert not result.absolute.is_present
    assert result.absolute.availability is Availability.COLLECTING
    assert result.absolute.note_key == "note.growth_needs_history"


def test_growth_on_empty_history_is_absent_not_zero() -> None:
    """Главное правило: отсутствие данных не равно нулевому росту."""
    result = compute_growth([], period_days=7, now=NOW)
    assert result.absolute.value is None
    assert result.percent.value is None


def test_growth_computes_absolute_and_percent() -> None:
    result = compute_growth(
        [snap(30, 1000), snap(15, 1100), snap(0, 1200)], period_days=30, now=NOW
    )
    assert result.absolute.value == 200
    assert result.percent.value == 20.0
    assert result.baseline_value == 1000
    assert result.current_value == 1200


def test_growth_can_be_negative() -> None:
    result = compute_growth([snap(30, 1000), snap(0, 900)], period_days=30, now=NOW)
    assert result.absolute.value == -100
    assert result.percent.value == -10.0


def test_growth_ignores_snapshots_without_subscribers() -> None:
    """Срез, в котором API не ответил, не должен считаться падением до нуля."""
    result = compute_growth(
        [snap(30, 1000), snap(10, None), snap(0, 1100)], period_days=30, now=NOW
    )
    assert result.absolute.value == 100


def test_growth_percent_undefined_from_zero_baseline() -> None:
    result = compute_growth([snap(10, 0), snap(0, 50)], period_days=30, now=NOW)
    assert result.absolute.value == 50
    assert not result.percent.is_present
    assert result.percent.note_key == "note.growth_zero_baseline"


def test_growth_window_limits_baseline() -> None:
    """За 7 дней берётся срез внутри окна, а не самый старый вообще."""
    series = [snap(30, 500), snap(6, 1000), snap(0, 1100)]
    week = compute_growth(series, period_days=7, now=NOW)
    month = compute_growth(series, period_days=30, now=NOW)
    assert week.absolute.value == 100
    assert month.absolute.value == 600


def test_growth_per_day_is_normalised_by_span() -> None:
    result = compute_growth([snap(10, 1000), snap(0, 1100)], period_days=30, now=NOW)
    assert result.per_day.value == 10.0


# ── вовлечённость ──────────────────────────────────────────────────
def test_engagement_without_posts_is_absent() -> None:
    stats = compute_engagement(posts=0, reactions_total=0, subscribers=1000)
    assert not stats.avg_reactions_per_post.is_present
    assert not stats.engagement_rate_percent.is_present


def test_engagement_rate_uses_reactions_per_subscriber() -> None:
    stats = compute_engagement(posts=10, reactions_total=500, subscribers=5000)
    assert stats.avg_reactions_per_post.value == 50.0
    assert stats.engagement_rate_percent.value == 1.0
    assert stats.reactions_per_1k_subscribers.value == 10.0


def test_engagement_without_subscribers_is_absent() -> None:
    stats = compute_engagement(posts=10, reactions_total=50, subscribers=None)
    assert not stats.engagement_rate_percent.is_present
    assert stats.engagement_rate_percent.note_key == "note.subscribers_unknown"


def test_views_based_err_is_always_absent() -> None:
    """Bot API не отдаёт просмотры — ERR по охвату не считается никогда."""
    stats = compute_engagement(posts=10, reactions_total=50, subscribers=1000)
    assert not stats.views_based_err.is_present
    assert stats.views_based_err.availability is Availability.UNAVAILABLE_API
    assert stats.views_based_err.note_key == "note.views_unavailable"


# ── ряды ───────────────────────────────────────────────────────────
def test_daily_series_keeps_last_value_per_day() -> None:
    # Первые два среза — один и тот же день, в ряд попадает поздний.
    points = build_daily_series([snap(1.5, 100), snap(1.1, 120), snap(0.5, 150)])
    assert [p.value for p in points] == [120, 150]


def test_daily_series_skips_missing_values() -> None:
    assert build_daily_series([snap(1, None)]) == []


def test_deltas_turn_levels_into_increments() -> None:
    points = build_daily_series([snap(2, 100), snap(1, 130), snap(0, 125)])
    assert [p.value for p in deltas(points)] == [30, -5]


def test_chart_labels_drop_unrenderable_glyphs() -> None:
    """Шрифт графиков не умеет цветные эмодзи — иначе вместо них пустые квадраты.

    Эмодзи приходят из названий каналов и подписей тиров, поэтому подписи
    графика чистятся. В тексте сообщений эмодзи остаются: их рисует Telegram.
    """
    assert _plain("🔥 Цифровой кочевник 🚀") == "Цифровой кочевник"
    assert _plain("💠 Pro") == "Pro"
    assert _plain("⭐ Stars") == "Stars"
    assert _plain("🌱") == ""
    assert _plain("Подписчики") == "Подписчики"
    assert _plain("SocialScore 684/1000") == "SocialScore 684/1000"


def test_chart_title_skips_empty_parts() -> None:
    """Канал с названием из одних эмодзи не должен давать заголовок « · 30 дн.»."""
    assert _join(_plain("🔥🔥🔥"), "30 дн.") == "30 дн."
    assert _join(_plain("Канал"), "30 дн.") == "Канал · 30 дн."
