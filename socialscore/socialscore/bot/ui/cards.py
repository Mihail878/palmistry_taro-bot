"""Сборка текстовых карточек.

Весь «честный» вывод собран здесь: недоступная метрика печатается
как «нет данных» или прочерк с пояснением, но никогда как ноль.

Вёрстка намеренно без линеек-разделителей: в Telegram их роль
выполняют пустая строка и жирное начертание. Числа и подписи,
которые читают колонкой, собираются в моноширинную таблицу —
в сообщении это выглядит как таблица, а не как список с точками.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from socialscore.bot.ui.format import (
    absent_marker,
    esc,
    fmt_date,
    fmt_float,
    fmt_int,
    fmt_percent,
    fmt_signed,
    mono_table,
    present,
    truncate,
)
from socialscore.core.capabilities import (
    CHANNEL_CAPABILITIES,
    PROFILE_CAPABILITIES,
    Availability,
    Capability,
)
from socialscore.db.models import ComparisonHistory
from socialscore.locales import Translator
from socialscore.ratings.engine import RatingResult
from socialscore.services.admin_service import AdminStats
from socialscore.services.channel_service import ChannelReport
from socialscore.services.comparison_service import ComparisonRow
from socialscore.services.profile_service import ProfileReport
from socialscore.services.user_service import UserDataSummary

AVAILABILITY_ICONS: dict[Availability, str] = {
    Availability.AVAILABLE: "✅",
    Availability.COLLECTING: "🕒",
    Availability.NEEDS_RIGHTS: "🔑",
    Availability.NEEDS_BUSINESS: "💼",
    Availability.UNAVAILABLE_API: "⛔️",
    Availability.PRO_ONLY: "⭐",
}

DASH = "—"
"""Прочерк в таблицах. Внутри <pre> разметка запрещена, курсив недоступен."""


def _count(value: float, plural_key: str, tr: Translator) -> str:
    """«18 420 подписчиков» — число жирным, слово в нужном падеже."""
    number = round(value)
    return f"{present(fmt_int(number, tr.locale))} {tr.plural(plural_key, number)}"


def _tier(rating: RatingResult) -> str:
    return f"{rating.tier.emoji} {rating.tier.title}"


def _score_line(rating: RatingResult, tr: Translator) -> list[str]:
    lines = [
        tr("channels.score_line", score=f"<b>{rating.score}</b>", tier=_tier(rating))
    ]
    if rating.is_preliminary:
        lines.append(
            "<i>"
            + tr(
                "channels.quality_line",
                percent=round(rating.data_quality * 100),
                max=rating.max_possible,
            )
            + "</i>"
        )
    return lines


# ── канал ──────────────────────────────────────────────────────────
def channel_card(report: ChannelReport, tr: Translator, *, interval_minutes: int) -> str:
    locale = tr.locale
    profile = report.profile
    lines: list[str] = [f"<b>{esc(profile.title) or esc(report.account.public_name)}</b>"]

    meta: list[str] = []
    if profile.username:
        meta.append(f"@{esc(profile.username)}")
    if report.observed_since:
        meta.append(
            tr(
                "channels.observed_since",
                date=fmt_date(report.observed_since, locale=locale),
            )
        )
    if meta:
        lines.append(" · ".join(meta))

    lines.append("")
    if profile.subscribers is None:
        lines.append(absent_marker(tr))
    else:
        lines.append(_count(profile.subscribers, "plural.subscribers", tr))

    growth = report.growth_30d
    if growth.absolute.is_present:
        line = tr(
            "channels.growth_for",
            value=present(fmt_signed(growth.absolute.value, locale)),
            period=f"30 {tr.plural('plural.days', 30)}",
        )
        if growth.percent.is_present:
            line += " · " + fmt_percent(
                float(growth.percent.value), 2, locale, signed=True
            )
        lines.append(line)
    else:
        lines.append(
            f"<i>{tr('channels.growth_pending', interval=interval_minutes)}</i>"
        )

    lines.append("")
    lines.append(
        " · ".join(
            (
                _count(report.posts_total, "plural.posts", tr),
                _count(report.engagement.reactions_total, "plural.reactions", tr),
            )
        )
    )

    average = report.engagement.avg_reactions_per_post
    rate = report.engagement.engagement_rate_percent
    details: list[str] = []
    if average.is_present:
        details.append(
            tr(
                "channels.per_post",
                value=present(fmt_float(float(average.value), 1, locale)),
            )
        )
    if rate.is_present:
        details.append(
            tr(
                "channels.engagement_label",
                value=present(fmt_percent(float(rate.value), 2, locale)),
            )
        )
    lines.append(
        " · ".join(details) if details else f"<i>{tr('channels.reactions_pending')}</i>"
    )

    # Просмотров и пересылок в Bot API нет — говорим это прямо, а не прочерком.
    lines.append("")
    lines.append(f"<i>{tr('channels.no_views_line')}</i>")

    lines.append("")
    lines.extend(_score_line(report.rating, tr))
    return "\n".join(lines)


def top_posts_card(report: ChannelReport, tr: Translator) -> str:
    """Лучшие посты, а пока реакций нет — просто последние.

    Пустой экран «ничего нет» при реально существующих постах выглядел бы
    как поломка, хотя бот всё видит: реакций в канале просто ещё не ставили.
    """
    if report.top_posts:
        posts, title, note = report.top_posts, tr("channels.top_posts_title"), None
    elif report.latest_posts:
        posts = report.latest_posts
        title = tr("channels.latest_posts_title")
        note = tr("channels.latest_posts_note")
    else:
        return tr("channels.no_posts_yet")

    lines = [title]
    for index, post in enumerate(posts, start=1):
        # Пустая строка перед каждым постом: без неё заголовки и курсивные
        # превью слипаются в сплошную простыню.
        lines.append("")
        lines.append(
            tr(
                "channels.post_line",
                index=index,
                date=fmt_date(post.published_at, locale=tr.locale),
                reactions=_count(post.reactions_total, "plural.reactions", tr),
                preview=esc(truncate(post.text_preview, 110)) or DASH,
            )
        )
    if note:
        lines.extend(["", f"<i>{note}</i>"])
    return "\n".join(lines)


# ── профиль ────────────────────────────────────────────────────────
def profile_card(report: ProfileReport, tr: Translator) -> str:
    locale = tr.locale
    data = report.data
    appearance = data.appearance

    display_name = " ".join(part for part in (data.first_name, data.last_name) if part)
    lines: list[str] = [f"<b>{esc(display_name) or f'id{data.telegram_id}'}</b>"]

    meta: list[str] = []
    if data.username:
        meta.append(f"@{esc(data.username)}")
    if data.is_premium:
        meta.append("Premium")
    if not appearance.has_photo:
        meta.append(tr("profile.line_no_photo"))
    if meta:
        lines.append(" · ".join(meta))

    facts: list[str] = []
    if data.is_premium is None:
        # Отсутствие значка Premium читается как «нет подписки», поэтому
        # неизвестный статус говорим словами, а не умолчанием.
        facts.append(
            tr("profile.premium_unknown", value=f"<i>{tr('common.unknown')}</i>")
        )
    if appearance.bio:
        facts.append(
            tr("profile.line_bio", value=present(esc(truncate(appearance.bio, 80))))
        )
    if appearance.birthdate:
        facts.append(
            tr("profile.line_birthdate", value=present(esc(appearance.birthdate)))
        )

    checks = (
        appearance.has_photo,
        appearance.accent_color_id is not None,
        appearance.profile_accent_color_id is not None,
        appearance.emoji_status_custom_emoji_id is not None,
        appearance.profile_background_custom_emoji_id is not None,
        appearance.has_personal_channel,
    )
    customised = sum(1 for check in checks if check)
    styling = (
        tr("profile.line_appearance_rich", count=customised, total=len(checks))
        if customised
        else tr("profile.line_appearance_plain")
    )
    if appearance.has_personal_channel:
        styling += ", " + tr("profile.line_personal_channel")
    facts.append(styling)
    if facts:
        lines.append("")
        lines.extend(facts)

    lines.append("")
    gifts = data.gifts
    if gifts is None or gifts.total == 0:
        lines.append(f"<i>{tr('profile.gifts_none')}</i>")
    else:
        head = [_count(gifts.total, "plural.gifts", tr)]
        if gifts.unique_total:
            head.append(
                tr(
                    "profile.gifts_collectible",
                    value=present(fmt_int(gifts.unique_total, locale)),
                )
            )
        if gifts.star_value:
            head.append(
                tr(
                    "profile.gifts_stars",
                    stars=present(fmt_int(gifts.star_value, locale)),
                )
            )
        lines.append(" · ".join(head))
        if gifts.rarest_name and gifts.rarest_rarity_per_mille:
            lines.append(
                tr(
                    "profile.gifts_rarest",
                    name=esc(gifts.rarest_name),
                    rarity=gifts.rarest_rarity_per_mille,
                )
            )

    if data.telegram_star_rating is not None:
        lines.append("")
        lines.append(
            tr(
                "profile.telegram_rating",
                rating=fmt_int(data.telegram_star_rating, locale),
                level=data.telegram_star_level
                if data.telegram_star_level is not None
                else DASH,
            )
        )
        # Рейтинг Telegram и SocialScore легко перепутать — разводим их явно.
        lines.append(tr("profile.telegram_rating_note"))

    lines.append("")
    lines.extend(_score_line(report.rating, tr))
    return "\n".join(lines)


# ── рейтинг ────────────────────────────────────────────────────────
def rating_breakdown(rating: RatingResult, tr: Translator) -> str:
    rows: list[list[str]] = []
    has_missing = False
    for component in rating.components:
        name = tr(f"cap.{component.key}")
        if component.available:
            rows.append([name, f"{round(component.points)} / {component.weight}"])
        else:
            rows.append([name, DASH])
            has_missing = True

    lines = [tr("rating.breakdown_title", score=rating.score), mono_table(rows, align="lr")]
    if has_missing:
        lines.append(f"<i>{tr('rating.missing_hint')}</i>")
    lines.append("")
    lines.extend(_score_line(rating, tr))
    if rating.is_preliminary:
        lines.append(tr("rating.preliminary", percent=round(rating.data_quality * 100)))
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
    table: list[list[str]] = [
        ["", tr("compare.col_left"), tr("compare.col_right")]
    ]
    has_missing = False
    for row in rows:
        left = _compare_value(row.left, row.key, tr)
        right = _compare_value(row.right, row.key, tr)
        has_missing = has_missing or DASH in (left, right)
        table.append([tr(f"cap.{row.key}"), left, right])

    if winner == "left":
        verdict = tr("compare.verdict_left", name=esc(left_name))
    elif winner == "right":
        verdict = tr("compare.verdict_right", name=esc(right_name))
    else:
        verdict = tr("compare.verdict_tie")

    lines = [
        tr("compare.side_left", name=esc(left_name)),
        tr("compare.side_right", name=esc(right_name)),
        mono_table(table, align="lrr"),
    ]
    if has_missing:
        lines.append(f"<i>{tr('compare.absent_hint')}</i>")
    lines.append("")
    lines.append(verdict)
    return "\n".join(lines)


def _compare_value(value: float | None, key: str, tr: Translator) -> str:
    """Значение для ячейки таблицы: без разметки, её внутри <pre> нельзя."""
    if value is None:
        return DASH
    locale = tr.locale
    if key == "engagement":
        return fmt_percent(value, 2, locale)
    if key == "reactions":
        return fmt_float(value, 1, locale)
    if key == "subscriber_growth":
        return fmt_signed(value, locale)
    return fmt_int(value, locale)


# ── справка по доступности ─────────────────────────────────────────
def limits_card(tr: Translator) -> str:
    rows: list[str] = []
    for group, title_key in (
        (CHANNEL_CAPABILITIES, "help.section_channel"),
        (PROFILE_CAPABILITIES, "help.section_profile"),
    ):
        rows.append(f"\n{tr(title_key)}")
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


def admin_card(stats: AdminStats, tr: Translator) -> str:
    """Служебная сводка для владельца бота: только агрегаты."""
    rows = [
        (tr("admin.users"), fmt_int(stats.users, tr.locale)),
        (tr("admin.active_24h"), fmt_int(stats.users_active_24h, tr.locale)),
        (tr("admin.blocked"), fmt_int(stats.users_blocked, tr.locale)),
        (tr("admin.channels"), fmt_int(stats.channels, tr.locale)),
        (tr("admin.channels_active"), fmt_int(stats.channels_active, tr.locale)),
        (tr("admin.snapshots"), fmt_int(stats.snapshots, tr.locale)),
        (tr("admin.snapshots_24h"), fmt_int(stats.snapshots_24h, tr.locale)),
        (tr("admin.posts"), fmt_int(stats.posts, tr.locale)),
        (tr("admin.pro"), fmt_int(stats.pro_subscriptions, tr.locale)),
        (tr("admin.alerts_24h"), fmt_int(stats.alerts_24h, tr.locale)),
    ]
    parts = [tr("admin.title"), "", mono_table(rows, align="lr")]
    if stats.oldest_snapshot_at is not None:
        # Без пустой строки: отступ под таблицей Telegram рисует сам.
        parts.append(
            tr("admin.since", date=fmt_date(stats.oldest_snapshot_at, locale=tr.locale))
        )
    parts.extend(["", f"<i>{tr('admin.privacy')}</i>"])
    return "\n".join(parts)


def comparison_log_card(
    entries: Sequence[ComparisonHistory],
    tr: Translator,
    *,
    name_of: Mapping[int, str] | None = None,
) -> str:
    """Список прошлых сравнений, по строке на каждое.

    Таблицей это верстать нельзя: названия каналов длинные, на телефоне
    третья колонка уезжает за экран. Поэтому победитель выделен жирным
    прямо в паре — колонка «кто впереди» не нужна.

    Для подключённого канала берётся сегодняшнее название: по этому
    списку человек выбирает, что повторить, и должен узнавать свои каналы
    даже после переименования. Для отключённого — то, что было записано
    тогда: сегодняшнего имени у него уже нет.
    """
    if not entries:
        return "\n".join([tr("compare.log_title"), "", tr("compare.log_empty")])

    known = name_of or {}
    lines = [tr("compare.log_title"), ""]
    for entry in entries:
        left = esc(known.get(entry.left_account_id) or entry.left_label)
        right = esc(known.get(entry.right_account_id) or entry.right_label)
        if entry.winner_account_id == entry.left_account_id:
            pair = f"<b>{left}</b> / {right}"
        elif entry.winner_account_id == entry.right_account_id:
            pair = f"{left} / <b>{right}</b>"
        else:
            pair = f"{left} / {right} · {tr('compare.draw')}"
        lines.append(
            tr(
                "compare.log_line",
                date=fmt_date(entry.created_at, locale=tr.locale),
                pair=pair,
            )
        )
    lines.extend(["", f"<i>{tr('compare.log_hint')}</i>"])
    return "\n".join(lines)


def my_data_card(summary: UserDataSummary, tr: Translator) -> str:
    """«Мои данные»: не описание политики, а конкретные строки в базе."""
    rows = [
        (tr("data.channels"), fmt_int(summary.channels, tr.locale)),
        (tr("data.snapshots"), fmt_int(summary.snapshots, tr.locale)),
        (tr("data.posts"), fmt_int(summary.posts, tr.locale)),
        (tr("data.ratings"), fmt_int(summary.ratings, tr.locale)),
        (tr("data.comparisons"), fmt_int(summary.comparisons, tr.locale)),
        (tr("data.notifications"), fmt_int(summary.notifications, tr.locale)),
    ]
    lines = [tr("settings.data_title"), "", mono_table(rows, align="lr")]
    if summary.since is not None:
        lines.append(tr("data.since", date=fmt_date(summary.since, locale=tr.locale)))
    lines.extend(["", tr("settings.data_card")])
    return "\n".join(lines)
