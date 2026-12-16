"""Тёмная тема графиков SocialScore.

Чёрно-синяя подложка, фиолетовые и синие акценты — один стиль
с карточками сообщений.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")  # без дисплея: рендерим в байты

import matplotlib.pyplot as plt
from matplotlib.figure import Figure

# ── палитра ────────────────────────────────────────────────────────
BG_DEEP = "#06070F"
BG_PANEL = "#0D1026"
GRID = "#1E2347"
TEXT_PRIMARY = "#E8EAFF"
TEXT_MUTED = "#8A91C4"

VIOLET = "#8B5CF6"
VIOLET_SOFT = "#A78BFA"
BLUE = "#3B82F6"
CYAN = "#22D3EE"
MAGENTA = "#D946EF"
GREEN = "#34D399"
RED = "#FB7185"

SERIES_COLORS = (VIOLET, BLUE, CYAN, MAGENTA, GREEN)

TIER_COLORS = {
    "beginner": "#64748B",
    "amateur": BLUE,
    "advanced": CYAN,
    "pro": VIOLET,
    "elite": MAGENTA,
    "legend": "#FBBF24",
}

RC_PARAMS: dict[str, object] = {
    "figure.facecolor": BG_DEEP,
    "axes.facecolor": BG_PANEL,
    "savefig.facecolor": BG_DEEP,
    "text.color": TEXT_PRIMARY,
    "axes.labelcolor": TEXT_MUTED,
    "axes.edgecolor": GRID,
    "axes.titlecolor": TEXT_PRIMARY,
    "axes.titlesize": 14,
    "axes.titleweight": "bold",
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "grid.alpha": 0.6,
    "xtick.color": TEXT_MUTED,
    "ytick.color": TEXT_MUTED,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.facecolor": BG_PANEL,
    "legend.edgecolor": GRID,
    "legend.labelcolor": TEXT_PRIMARY,
    "font.size": 10,
    "figure.dpi": 160,
    "savefig.dpi": 160,
    "figure.autolayout": True,
}


def dark_style():
    """Контекст-менеджер со стилем SocialScore."""
    return plt.rc_context(RC_PARAMS)


def style_axes(ax) -> None:
    """Убирает лишние рамки, оставляет минималистичную сетку."""
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.grid(axis="x", visible=False)


def add_watermark(fig: Figure) -> None:
    """Подпись под графиком.

    Координата по вертикали отрицательная намеренно: внутри области фигуры
    подпись наезжала на последнюю метку оси X. ``bbox_inches="tight"``
    при сохранении включает её в кадр.
    """
    fig.text(
        1.0,
        -0.02,
        "SocialScore",
        ha="right",
        va="top",
        color=TEXT_MUTED,
        fontsize=8,
        alpha=0.7,
    )
