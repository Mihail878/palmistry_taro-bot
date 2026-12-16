"""Рендер графиков в PNG-байты.

Matplotlib синхронный и не быстрый, поэтому рендер уводится
в отдельный поток — event loop бота не блокируется.
"""

from __future__ import annotations

import asyncio
import io
import re
from datetime import date

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.patches import Wedge

from socialscore.analytics.series import DailyPoint
from socialscore.charts import theme
from socialscore.ratings.tiers import MAX_SCORE, TIERS

# Matplotlib рисует шрифтом DejaVu/Inter, в котором нет цветных эмодзи:
# любой такой символ превращается в пустой квадрат (tofu). А эмодзи приходят
# и в названиях каналов, и в подписях тиров, поэтому текст для графика чистится.
# В текстовых сообщениях эмодзи остаются — их рисует сам Telegram.
_PICTOGRAPHS = re.compile(
    "["
    "\U0001F000-\U0001FAFF"  # эмодзи, пиктограммы, флаги
    "\u2600-\u27BF"  # разные символы и dingbats
    "\u2B00-\u2BFF"  # стрелки и символы, в том числе ⭐
    "\uFE00-\uFE0F"  # селекторы начертания
    "\u200D\u20E3"  # ZWJ и комбинирующий keycap
    "]+"
)


def _plain(text: str) -> str:
    """Убирает из подписи символы, которые шрифт графика не умеет рисовать."""
    return " ".join(_PICTOGRAPHS.sub(" ", text).split())


def _join(*parts: str) -> str:
    return " · ".join(part for part in parts if part)


def _figure_to_png(fig) -> bytes:
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return buffer.getvalue()


async def _render(func, *args, **kwargs) -> bytes:
    return await asyncio.to_thread(func, *args, **kwargs)


# ── подписчики ─────────────────────────────────────────────────────
def _subscribers_chart(
    points: list[DailyPoint], *, title: str, period_label: str, y_label: str
) -> bytes:
    with theme.dark_style():
        fig, ax = plt.subplots(figsize=(8, 4))
        days = [p.day for p in points]
        values = [p.value for p in points]

        ax.plot(
            days,
            values,
            color=theme.VIOLET,
            linewidth=2.4,
            marker="o",
            markersize=4,
            markerfacecolor=theme.BG_DEEP,
            markeredgecolor=theme.VIOLET_SOFT,
            markeredgewidth=1.6,
        )
        ax.fill_between(days, values, min(values), color=theme.VIOLET, alpha=0.18)

        ax.set_title(_join(_plain(title), _plain(period_label)))
        ax.set_ylabel(_plain(y_label))
        theme.style_axes(ax)
        _format_date_axis(ax, days)

        delta = values[-1] - values[0]
        sign = "+" if delta > 0 else ""
        ax.annotate(
            f"{sign}{delta:,}".replace(",", " "),
            xy=(days[-1], values[-1]),
            xytext=(-6, 10),
            textcoords="offset points",
            ha="right",
            color=theme.GREEN if delta >= 0 else theme.RED,
            fontsize=11,
            fontweight="bold",
        )
        theme.add_watermark(fig)
        return _figure_to_png(fig)


async def render_subscribers_chart(
    points: list[DailyPoint], *, title: str, period_label: str, y_label: str = "Подписчики"
) -> bytes:
    return await _render(
        _subscribers_chart, points, title=title, period_label=period_label, y_label=y_label
    )


# ── активность публикаций ──────────────────────────────────────────
def _posting_activity_chart(
    points: list[tuple[date, int]], *, title: str, period_label: str, y_label: str
) -> bytes:
    with theme.dark_style():
        fig, ax = plt.subplots(figsize=(8, 3.4))
        days = [p[0] for p in points]
        values = [p[1] for p in points]
        ax.bar(days, values, color=theme.BLUE, width=0.7, alpha=0.9)
        ax.set_title(_join(_plain(title), _plain(period_label)))
        ax.set_ylabel(_plain(y_label))
        ax.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
        theme.style_axes(ax)
        _format_date_axis(ax, days)
        theme.add_watermark(fig)
        return _figure_to_png(fig)


async def render_posting_activity_chart(
    points: list[tuple[date, int]],
    *,
    title: str,
    period_label: str,
    y_label: str = "Постов в день",
) -> bytes:
    return await _render(
        _posting_activity_chart,
        points,
        title=title,
        period_label=period_label,
        y_label=y_label,
    )


# ── шкала рейтинга ─────────────────────────────────────────────────
def _rating_gauge(
    score: int, *, tier_key: str, title: str, subtitle: str, max_possible: int | None
) -> bytes:
    with theme.dark_style():
        fig, ax = plt.subplots(figsize=(6, 3.6))
        ax.set_xlim(-1.15, 1.15)
        ax.set_ylim(-0.25, 1.2)
        ax.axis("off")
        ax.set_facecolor(theme.BG_DEEP)
        fig.set_facecolor(theme.BG_DEEP)

        # Сегменты уровней по полукругу.
        for tier in TIERS:
            start = 180 - tier.low / MAX_SCORE * 180
            end = 180 - (tier.high + 1) / MAX_SCORE * 180
            ax.add_patch(
                Wedge(
                    (0, 0),
                    1.0,
                    end,
                    start,
                    width=0.26,
                    facecolor=theme.TIER_COLORS.get(tier.key, theme.GRID),
                    alpha=0.32,
                    edgecolor=theme.BG_DEEP,
                    linewidth=1.5,
                )
            )

        # Потолок при текущих данных.
        if max_possible is not None and max_possible < MAX_SCORE:
            ax.add_patch(
                Wedge(
                    (0, 0),
                    1.0,
                    0.0,
                    180 - max_possible / MAX_SCORE * 180,
                    width=0.26,
                    facecolor=theme.BG_DEEP,
                    alpha=0.55,
                    hatch="///",
                    edgecolor=theme.GRID,
                    linewidth=0.0,
                )
            )

        # Достигнутая часть.
        ax.add_patch(
            Wedge(
                (0, 0),
                1.0,
                180 - score / MAX_SCORE * 180,
                180,
                width=0.26,
                facecolor=theme.TIER_COLORS.get(tier_key, theme.VIOLET),
                alpha=0.95,
                edgecolor=theme.BG_DEEP,
                linewidth=1.2,
            )
        )

        ax.text(0, 0.30, f"{score}", ha="center", va="center", fontsize=40,
                fontweight="bold", color=theme.TEXT_PRIMARY)
        ax.text(0, 0.11, f"/ {MAX_SCORE}", ha="center", va="center",
                fontsize=11, color=theme.TEXT_MUTED)
        ax.text(0, -0.1, _plain(subtitle), ha="center", va="center", fontsize=13,
                fontweight="bold", color=theme.TIER_COLORS.get(tier_key, theme.VIOLET))
        ax.set_title(_plain(title), pad=14)
        theme.add_watermark(fig)
        return _figure_to_png(fig)


async def render_rating_gauge(
    score: int,
    *,
    tier_key: str,
    title: str,
    subtitle: str,
    max_possible: int | None = None,
) -> bytes:
    return await _render(
        _rating_gauge,
        score,
        tier_key=tier_key,
        title=title,
        subtitle=subtitle,
        max_possible=max_possible,
    )


# ── сравнение ──────────────────────────────────────────────────────
def _comparison_chart(
    labels: list[str],
    left_values: list[float],
    right_values: list[float],
    *,
    left_name: str,
    right_name: str,
    title: str,
) -> bytes:
    with theme.dark_style():
        height = max(3.0, 0.8 * len(labels) + 1.4)
        fig, ax = plt.subplots(figsize=(8, height))
        positions = range(len(labels))
        bar_height = 0.38

        ax.barh(
            [p + bar_height / 2 for p in positions],
            left_values,
            height=bar_height,
            color=theme.VIOLET,
            label=_plain(left_name),
        )
        ax.barh(
            [p - bar_height / 2 for p in positions],
            right_values,
            height=bar_height,
            color=theme.BLUE,
            label=_plain(right_name),
        )
        ax.set_yticks(list(positions))
        ax.set_yticklabels([_plain(label) for label in labels])
        ax.set_title(_plain(title), pad=26)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", visible=True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        # Легенда внутри осей закрывала бы нижние столбцы: у горизонтальных
        # баров данные доходят до правого края. Выносим её под заголовок.
        ax.legend(
            loc="lower center",
            bbox_to_anchor=(0.5, 1.0),
            ncol=2,
            frameon=False,
        )
        theme.add_watermark(fig)
        return _figure_to_png(fig)


async def render_comparison_chart(
    labels: list[str],
    left_values: list[float],
    right_values: list[float],
    *,
    left_name: str,
    right_name: str,
    title: str,
) -> bytes:
    return await _render(
        _comparison_chart,
        labels,
        left_values,
        right_values,
        left_name=left_name,
        right_name=right_name,
        title=title,
    )


def _format_date_axis(ax, days: list[date]) -> None:
    if not days:
        return
    span = (days[-1] - days[0]).days if len(days) > 1 else 0
    if span > 60:
        locator = mdates.AutoDateLocator(minticks=4, maxticks=8)
        fmt = mdates.DateFormatter("%d.%m")
    elif span > 14:
        locator = mdates.WeekdayLocator(byweekday=mdates.MO)
        fmt = mdates.DateFormatter("%d.%m")
    else:
        locator = mdates.DayLocator(interval=max(1, span // 7 or 1))
        fmt = mdates.DateFormatter("%d.%m")
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(fmt)
