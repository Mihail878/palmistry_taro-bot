"""Сборка текстовых карточек.

Весь «честный» вывод собран здесь: недоступные метрики печатаются
как «нет данных» с причиной, а не как ноль.
"""

from __future__ import annotations

from socialscore.bot.ui.format import (
    NBSP,
    absent_marker,
    esc,
    fmt_bool,
    fmt_date,
    fmt_int,
    fmt_measurement,
    fmt_percent,
    fmt_signed,
    present,
    truncate,
)
from socialscore.core.capabilities import (
    CHANNEL_CAPABILITIES,
    PROFILE_CAPABILITIES,
    Availability,
    Capability,
)
from socialscore.locales import Translator
from socialscore.ratings.engine import RatingResult
from socialscore.services.channel_service import ChannelReport
from socialscore.services.comparison_service import ComparisonRow
from socialscore.services.profile_service import ProfileReport

AVAILABILITY_ICONS: dict[Availability, str] = {
    Availability.AVAILABLE: "✅",
    Availability.COLLECTING: "🕒",
    Availability.NEEDS_RIGHTS: "🔑",
    Availability.NEEDS_BUSINESS: "💼",
    Availability.UNAVAILABLE_API: "⛔️",
    Availability.PRO_ONLY: "⭐",
}


# ── канал ──────────────────────────────────────────────────────────
def channel_card(report: ChannelReport, tr: Translator, *, interval_minutes: int) -> str:
    profile = report.profile
    growth = report.growth_30d

    if growth.absolute.is_present:
        growth_block = tr(
            "channels.growth_line",
            days=30,
            absolute=fmt_signed(growth.absolute.value),
            percent=fmt_percent(
                float(growth.percent.value) if growth.percent.is_present else None
            ),
        )
    else:
        growth_block = tr("channels.growth_pending", days=30)

    quality_line = ""
    if report.rating.is_preliminary:
        quality_line = tr(
            "channels.quality_line",
            percent=round(report.rating.data_quality * 100),
            max=report.rating.max_possible,
        )

    return tr(
        "channels.detail",
        title=esc(profile.title) or report.account.public_name,
        username_line=(
            tr("channels.username_line", username=esc(profile.username))
            if profile.username
            else ""
        ),
        subscribers=fmt_int(profile.subscribers),
        growth_block=growth_block,
        posts=fmt_int(report.posts_total),
        reactions=fmt_int(report.engagement.reactions_total),
        avg_reactions=fmt_measurement(
            report.engagement.avg_reactions_per_post, tr, kind="float"
        ),
        engagement=fmt_measurement(
            report.engagement.engagement_rate_percent, tr, kind="percent", digits=3
        ),
        # Просмотров и пересылок нет в Bot API — показываем это прямо.
        views=absent_marker(tr),
        forwards=absent_marker(tr),
        score=report.rating.score,
        tier=f"{report.rating.tier.emoji} {report.rating.tier.title}",
        quality_line=quality_line,
    )


def top_posts_card(report: ChannelReport, tr: Translator) -> str:
    if not report.top_posts:
        return tr("channels.no_posts_yet")
    lines = [tr("channels.top_posts_title")]
    for index, post in enumerate(report.top_posts, start=1):
        lines.append(
            tr(
                "channels.post_line",
                index=index,
                date=fmt_date(post.published_at),
                reactions=fmt_int(post.reactions_total),
                preview=esc(truncate(post.text_preview, 110)) or "—",
            )
        )
    return "\n".join(lines)


# ── профиль ────────────────────────────────────────────────────────
def profile_card(report: ProfileReport, tr: Translator) -> str:
    data = report.data
    appearance = data.appearance

    appearance_checks = [
        appearance.has_photo,
        appearance.accent_color_id is not None,
        appearance.profile_accent_color_id is not None,
        appearance.emoji_status_custom_emoji_id is not None,
        appearance.profile_background_custom_emoji_id is not None,
        appearance.has_personal_channel,
    ]
    customised = sum(appearance_checks)
    appearance_text = (
        tr("profile.appearance_rich", count=customised, total=len(appearance_checks))
        if customised
        else tr("profile.appearance_plain")
    )

    if data.gifts is None or data.gifts.total == 0:
        gifts_block = tr("profile.gifts_none")
    else:
        gifts = data.gifts
        rarest_line = (
            tr(
                "profile.gifts_rarest",
                name=esc(gifts.rarest_name) or "—",
                rarity=gifts.rarest_rarity_per_mille,
            )
            if gifts.rarest_rarity_per_mille
            else ""
        )
        gifts_block = tr(
            "profile.gifts_block",
            total=fmt_int(gifts.total),
            unique=fmt_int(gifts.unique_total),
            regular=fmt_int(gifts.regular_total),
            stars=fmt_int(gifts.star_value),
            rarest_line=rarest_line,
        )

    telegram_rating_block = ""
    if data.telegram_star_rating is not None:
        telegram_rating_block = tr(
            "profile.telegram_rating",
            rating=fmt_int(data.telegram_star_rating),
            level=data.telegram_star_level if data.telegram_star_level is not None else "—",
        )

    quality_line = ""
    if report.rating.is_preliminary:
        quality_line = tr(
            "channels.quality_line",
            percent=round(report.rating.data_quality * 100),
            max=report.rating.max_possible,
        )

    display_name = " ".join(p for p in (data.first_name, data.last_name) if p)
    return tr(
        "profile.card",
        name=esc(display_name) or f"id{data.telegram_id}",
        username_line=(
            tr("channels.username_line", username=esc(data.username))
            if data.username
            else ""
        ),
        premium=present(fmt_bool(data.is_premium, tr)),
        photo=present(fmt_bool(appearance.has_photo, tr)),
        bio=present(esc(truncate(appearance.bio, 80))) if appearance.bio else absent_marker(tr),
        birthdate=present(appearance.birthdate) if appearance.birthdate else absent_marker(tr),
        appearance=present(appearance_text),
        personal_channel=present(fmt_bool(appearance.has_personal_channel, tr)),
        gifts_block=gifts_block,
        telegram_rating_block=telegram_rating_block,
        score=report.rating.score,
        tier=f"{report.rating.tier.emoji} {report.rating.tier.title}",
        quality_line=quality_line,
    )


# ── рейтинг ────────────────────────────────────────────────────────
def rating_breakdown(rating: RatingResult, tr: Translator) -> str:
    lines = [tr("rating.breakdown_title"), "━━━━━━━━━━━━━━━━━━━━"]
    for component in rating.components:
        name = tr(f"cap.{component.key}")
        if component.available:
            lines.append(
                tr(
                    "rating.component_line",
                    status="✅",
                    name=name,
                    points=round(component.points),
                    weight=component.weight,
                )
            )
        else:
            lines.append(
                tr("rating.component_missing", status="🕒", name=name)
            )
    lines.append("━━━━━━━━━━━━━━━━━━━━")
    lines.append(
        f"🏆 <b>{rating.score}</b>{NBSP}/{NBSP}1000 · "
        f"{rating.tier.emoji} {rating.tier.title}"
    )
    if rating.is_preliminary:
        lines.append("")
        lines.append(
            tr("rating.preliminary", percent=round(rating.data_quality * 100))
        )
    return "\n".join(lines)


# ── сравнение ──────────────────────────────────────────────────────
def comparison_card(
    rows: list[ComparisonRow],
    *,
    left_name: str,
    right_name: str,
    winner: str | None,
    tr: Translator,
) -> str:
    rendered: list[str] = []
    for row in rows:
        left = _compare_value(row.left, row.key, tr)
        right = _compare_value(row.right, row.key, tr)
        rendered.append(
            tr(
                "compare.row",
                icon=row.icon,
                name=tr(f"cap.{row.key}"),
                left=left,
                right=right,
            )
        )

    if winner == "left":
        verdict = tr("compare.verdict_left", name=esc(left_name))
    elif winner == "right":
        verdict = tr("compare.verdict_right", name=esc(right_name))
    else:
        verdict = tr("compare.verdict_tie")

    return tr(
        "compare.result",
        left=esc(left_name),
        right=esc(right_name),
        rows="\n".join(rendered),
        verdict=verdict,
    )


def _compare_value(value: float | None, key: str, tr: Translator) -> str:
    if value is None:
        return absent_marker(tr)
    if key == "engagement":
        return fmt_percent(value, 3)
    if key in {"reactions"}:
        return f"{value:.1f}".rstrip("0").rstrip(".")
    if key == "subscriber_growth":
        return fmt_signed(value)
    return fmt_int(value)


# ── справка по доступности ─────────────────────────────────────────
def limits_card(tr: Translator) -> str:
    rows: list[str] = []
    for group, title in (
        (CHANNEL_CAPABILITIES, "📊"),
        (PROFILE_CAPABILITIES, "👤"),
    ):
        rows.append(f"\n{title}")
        for capability in group.values():
            rows.append(_capability_row(capability, tr))
    return tr("help.limits_card", rows="\n".join(rows).strip())


def _capability_row(capability: Capability, tr: Translator) -> str:
    icon = AVAILABILITY_ICONS.get(capability.availability, "•")
    source = capability.source if capability.is_present else tr("common.no_data")
    return tr(
        "help.limits_row",
        icon=icon,
        name=tr(f"cap.{capability.key}"),
        source=source,
    )
