"""Реестр доступности и то, как он попадает в сообщения."""

from __future__ import annotations

import dataclasses
from datetime import UTC, datetime, timedelta

import pytest

from socialscore.analytics import compute_engagement, compute_growth
from socialscore.bot.ui.cards import (
    channel_card,
    comparison_card,
    limits_card,
    profile_card,
    rating_breakdown,
)
from socialscore.bot.ui.format import (
    fmt_int,
    fmt_measurement,
    fmt_percent,
    fmt_signed,
    truncate,
)
from socialscore.core.capabilities import (
    CHANNEL_CAPABILITIES,
    PROFILE_CAPABILITIES,
    Availability,
    available_channel_metrics,
    unavailable_channel_metrics,
)
from socialscore.db.models import ConnectedAccount, Platform
from socialscore.integrations.base import (
    ChannelProfile,
    GiftSummary,
    ProfileAppearance,
    ProfileData,
)
from socialscore.locales import Translator
from socialscore.locales.en import MESSAGES as EN
from socialscore.locales.ru import MESSAGES as RU
from socialscore.ratings.channel import ChannelRatingInput, score_channel
from socialscore.ratings.profile import ProfileRatingInput, score_profile
from socialscore.services import ComparisonService
from socialscore.services.channel_service import ChannelReport
from socialscore.services.comparison_service import ComparisonRow
from socialscore.services.profile_service import ProfileReport

TR = Translator("ru")
TR_EN = Translator("en")


# ── реестр ─────────────────────────────────────────────────────────
def test_views_are_declared_unavailable() -> None:
    """Просмотров нет в Bot API — реестр обязан это фиксировать."""
    for key in ("views", "avg_views", "forwards"):
        capability = CHANNEL_CAPABILITIES[key]
        assert capability.availability is Availability.UNAVAILABLE_API
        assert capability.is_present is False
        assert capability.note_key is not None


def test_unavailable_metrics_offer_legal_alternative() -> None:
    for capability in CHANNEL_CAPABILITIES.values():
        if capability.availability is Availability.UNAVAILABLE_API:
            assert capability.alternative_key, capability.key


def test_subscribers_are_available() -> None:
    assert CHANNEL_CAPABILITIES["subscribers"].availability is Availability.AVAILABLE
    assert "subscribers" in available_channel_metrics()
    assert "views" in unavailable_channel_metrics()


def test_third_party_profile_lookup_is_declared_impossible() -> None:
    capability = PROFILE_CAPABILITIES["third_party_lookup"]
    assert capability.availability is Availability.UNAVAILABLE_API
    assert capability.alternative_key == "alt.third_party"


def test_gifts_are_available_via_official_method() -> None:
    assert PROFILE_CAPABILITIES["gifts"].source == "getUserGifts"
    assert PROFILE_CAPABILITIES["gifts"].is_present


# ── форматирование ─────────────────────────────────────────────────
def test_absent_measurement_never_renders_as_zero() -> None:
    growth = compute_growth([], period_days=30)
    rendered = fmt_measurement(growth.absolute, TR)
    assert "0" not in rendered
    assert "нет данных" in rendered


def test_present_measurement_renders_value() -> None:
    engagement = compute_engagement(posts=4, reactions_total=80, subscribers=1000)
    assert fmt_measurement(engagement.avg_reactions_per_post, TR, kind="float") == "<b>20</b>"


@pytest.mark.parametrize(
    ("value", "expected"),
    [(None, "—"), (0, "0"), (1234, "1\u00a0234"), (1234567, "1\u00a0234\u00a0567")],
)
def test_int_formatting(value: int | None, expected: str) -> None:
    assert fmt_int(value) == expected


def test_signed_and_percent_formatting() -> None:
    assert fmt_signed(150) == "+150"
    # Настоящий минус U+2212, а не дефис: в тексте он ровнее и той же ширины.
    assert fmt_signed(-20) == "\u221220"
    # Знак «плюс» — только у изменений; уровень печатается без него.
    assert fmt_percent(3.5, signed=True) == "+3,5\u202f%"
    assert fmt_percent(3.5) == "3,5\u202f%"
    assert fmt_percent(3.5, locale="en") == "3.5%"
    assert fmt_percent(None) == "—"


def test_truncate_collapses_whitespace() -> None:
    assert truncate("а  б\n\nв", 10) == "а б в"
    assert truncate("x" * 50, 10).endswith("…")


# ── карточки ───────────────────────────────────────────────────────
def _report(subscribers: int | None = 12_000, posts: int = 0) -> ChannelReport:
    profile = ChannelProfile(
        external_id="-100123",
        title="Демо-канал",
        username="demo",
        description="Описание канала длиной больше двадцати символов",
        subscribers=subscribers,
        has_photo=True,
        max_reaction_count=11,
    )
    growth = compute_growth([], period_days=30)
    engagement = compute_engagement(
        posts=posts, reactions_total=posts * 10, subscribers=subscribers
    )
    rating = score_channel(
        ChannelRatingInput(
            profile=profile,
            growth_30d=growth,
            engagement=engagement,
            posts_30d=posts,
            active_days_30d=posts,
            history_days=0,
        )
    )
    return ChannelReport(
        account=ConnectedAccount(
            id=1, user_id=1, platform=Platform.TELEGRAM, external_id="-100123",
            title="Демо-канал",
        ),
        profile=profile,
        growth_7d=growth,
        growth_30d=growth,
        engagement=engagement,
        rating=rating,
        posts_total=posts,
        posts_30d=posts,
        snapshots_count=1,
        observed_since=datetime.now(UTC) - timedelta(days=1),
        top_posts=[],
        latest_posts=[],
    )


def test_channel_card_marks_views_as_unavailable() -> None:
    card = channel_card(_report(), TR, interval_minutes=60)
    assert "Просмотров и пересылок в Bot API нет" in card
    # Ноль вместо отсутствующих данных — главное, чего быть не должно.
    assert "Просмотры: <b>0</b>" not in card


def test_channel_card_shows_collecting_growth_not_zero() -> None:
    card = channel_card(_report(), TR, interval_minutes=60)
    assert "Прирост появится" in card
    assert "<b>0</b> за 30" not in card


def test_channel_card_reports_preliminary_ceiling() -> None:
    card = channel_card(_report(), TR, interval_minutes=60)
    assert "потолок сейчас" in card


def test_channel_card_renders_in_english() -> None:
    card = channel_card(_report(), TR_EN, interval_minutes=60)
    assert "no views and no forwards" in card
    assert "subscribers" in card
    # Английские разряды — запятой, русские — неразрывным пробелом.
    assert "12,000" in card


def test_rating_breakdown_lists_missing_components() -> None:
    text = rating_breakdown(_report().rating, TR)
    assert "Прочерк" in text, "неизмеренная компонента должна быть объяснена"
    assert "Аудитория" in text
    assert "<pre>" in text and "1000" in text
    # Неизмеренная компонента не должна выглядеть как честный ноль.
    assert "0 / 20" not in text


def test_profile_card_handles_absent_gifts() -> None:
    data = ProfileData(
        telegram_id=1,
        username=None,
        first_name="Тест",
        last_name=None,
        language_code="ru",
        is_premium=None,
        appearance=ProfileAppearance(),
        gifts=None,
        telegram_star_rating=None,
        telegram_star_level=None,
        missing=("gifts",),
    )
    rating = score_profile(ProfileRatingInput(data))
    card = profile_card(ProfileReport(data=data, rating=rating, snapshot=None), TR)
    assert "скрыты настройками" in card
    assert "Premium: <i>неизвестно</i>" in card


def test_profile_card_separates_telegram_rating_from_socialscore() -> None:
    data = ProfileData(
        telegram_id=1,
        username="tester",
        first_name="Тест",
        last_name=None,
        language_code="ru",
        is_premium=True,
        appearance=ProfileAppearance(has_photo=True, bio="Био"),
        gifts=GiftSummary(5, 2, 3, 250, "Shard", 7),
        telegram_star_rating=900,
        telegram_star_level=9,
    )
    rating = score_profile(ProfileRatingInput(data))
    card = profile_card(ProfileReport(data=data, rating=rating, snapshot=None), TR)
    assert "Рейтинг Telegram: <b>900</b>" in card
    assert "не наша оценка" in card
    # Две оценки рядом легко перепутать — проверяем, что они разделены.
    assert "<b>500</b> из 1000" in card


def test_comparison_card_marks_unavailable_rows() -> None:
    rows = [
        ComparisonRow("subscribers", "👥", 12_000.0, 8_600.0),
        ComparisonRow("views", "👁", None, None, note_key="note.views_unavailable"),
        ComparisonRow("rating", "🏆", 642.0, 588.0),
    ]
    card = comparison_card(
        rows, left_name="@a", right_name="@b", winner="left", tr=TR
    )
    assert "Просмотры" in card
    assert "Прочерк" in card
    assert "Впереди <b>@a</b>" in card
    # В таблице недоступная метрика — прочерк, но не ноль.
    assert "Просмотры         0" not in card


def test_every_comparison_metric_has_a_localised_name() -> None:
    """Карточка берёт заголовок строки из cap.<ключ>; отсутствующий ключ виден как литерал.

    Ключ `rating` однажды так и утёк: в сравнении он есть, а в каталогах не было,
    и пользователь видел строку «cap.rating» вместо названия метрики.
    """
    rows = ComparisonService.build_rows(_report(subscribers=12_000), _report(subscribers=8_600))
    assert rows, "сравнение обязано возвращать строки"
    for row in rows:
        for catalog in (RU, EN):
            assert f"cap.{row.key}" in catalog, row.key
    card = comparison_card(rows, left_name="@a", right_name="@b", winner="left", tr=TR)
    assert "cap." not in card, "в карточку попал неразрешённый ключ локализации"


def test_limits_card_lists_every_capability() -> None:
    card = limits_card(TR)
    for key in (*CHANNEL_CAPABILITIES, *PROFILE_CAPABILITIES):
        assert TR(f"cap.{key}") in card


# ── «Лучшие посты», когда реакций ещё нет ──────────────────────────
def _post(message_id: int, *, reactions: int, text: str):
    from socialscore.db.models import Post

    return Post(
        id=message_id,
        account_id=1,
        message_id=message_id,
        published_at=datetime.now(UTC) - timedelta(days=message_id),
        text_preview=text,
        content_type="text",
        has_media=False,
        reactions_total=reactions,
    )


def test_top_posts_fall_back_to_latest_when_no_reactions() -> None:
    """Пустой экран при существующих постах выглядел бы как поломка."""
    from socialscore.bot.ui.cards import top_posts_card

    report = dataclasses.replace(
        _report(), latest_posts=[_post(1, reactions=0, text="Свежий пост")]
    )
    card = top_posts_card(report, TR)
    assert "Последние посты" in card
    assert "Свежий пост" in card
    assert "Реакций ещё не было" in card
    # Ноль реакций — настоящий факт, его показывать можно и нужно.
    assert "<b>0</b> реакций" in card


def test_top_posts_prefer_reactions_when_there_are_any() -> None:
    from socialscore.bot.ui.cards import top_posts_card

    report = dataclasses.replace(
        _report(),
        top_posts=[_post(2, reactions=7, text="Залетело")],
        latest_posts=[_post(1, reactions=0, text="Свежий пост")],
    )
    card = top_posts_card(report, TR)
    assert "Лучшие посты по реакциям" in card
    assert "Залетело" in card
    assert "Свежий пост" not in card


def test_no_posts_at_all_says_so_plainly() -> None:
    from socialscore.bot.ui.cards import top_posts_card

    card = top_posts_card(_report(), TR)
    assert "ещё не видел ни одного поста" in card
