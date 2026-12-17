"""Сторож за экранированием чужого текста.

Название канала, имя человека и текст поста пишет не разработчик.
В них может оказаться «&» или «<», а сообщения бот отправляет с
``parse_mode="HTML"``. Неэкранированное значение ломает разбор
разметки, и Telegram отказывается отправить сообщение целиком —
то есть пользователь не получает вообще ничего. Ошибка при этом
не видна ни на одном экране, пока у кого-нибудь не появится канал
с амперсандом в названии.

Поэтому проверка статическая: разбираем исходники и смотрим, что
чужие значения попадают в тексты только через ``esc``.
"""

from __future__ import annotations

import ast
import pathlib

import pytest

from socialscore.analytics import compute_engagement, compute_growth
from socialscore.bot.ui.cards import channel_card, comparison_card, profile_card
from socialscore.db.models import ConnectedAccount, Platform
from socialscore.integrations.base import ChannelProfile, ProfileAppearance, ProfileData
from socialscore.locales import Translator
from socialscore.ratings.channel import ChannelRatingInput, score_channel
from socialscore.ratings.profile import ProfileRatingInput, score_profile
from socialscore.services.channel_service import ChannelReport
from socialscore.services.profile_service import ProfileReport

PACKAGE = pathlib.Path(__file__).resolve().parent.parent / "socialscore"

FOREIGN = frozenset(
    {
        "public_name",
        "title",
        "first_name",
        "last_name",
        "username",
        "bio",
        "text_preview",
        "rarest_name",
    }
)
"""Поля, которые заполняет не разработчик, а пользователь Telegram."""

OURS = frozenset({"tier", "intent", "plan", "limits"})
"""У этих объектов ``title`` — наша строка, а не чужая."""

SAFE_WRAPPERS = frozenset({"esc", "truncate"})
"""``truncate`` сама ничего не экранирует, но после неё всегда идёт ``esc``."""

RENDERERS = frozenset({"t", "tr", "_"})
"""Вызовы, собирающие текст сообщения по ключу локали."""


def _translator_calls(tree: ast.AST) -> list[ast.Call]:
    """Вызовы вида ``tr("ключ", ...)`` и ``Translator(locale)("ключ", ...)``."""
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        direct = isinstance(func, ast.Name) and func.id in RENDERERS
        inline = (
            isinstance(func, ast.Call)
            and isinstance(func.func, ast.Name)
            and func.func.id == "Translator"
        )
        if direct or inline:
            found.append(node)
    return found


def _is_escaped(value: ast.expr) -> bool:
    if isinstance(value, ast.Call):
        name = value.func
        if isinstance(name, ast.Name) and name.id in SAFE_WRAPPERS:
            return True
    return False


def _foreign_attribute(value: ast.expr) -> str | None:
    """Имя чужого поля, если выражение читает его напрямую."""
    if not isinstance(value, ast.Attribute) or value.attr not in FOREIGN:
        return None
    owner = value.value
    if isinstance(owner, ast.Name) and owner.id in OURS:
        return None
    if isinstance(owner, ast.Attribute) and owner.attr in OURS:
        return None
    return value.attr


def test_foreign_text_reaches_messages_only_through_esc() -> None:
    offenders: list[str] = []
    for path in sorted(PACKAGE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for call in _translator_calls(tree):
            for kw in call.keywords:
                if kw.arg is None or _is_escaped(kw.value):
                    continue
                attr = _foreign_attribute(kw.value)
                if attr is not None:
                    where = path.relative_to(PACKAGE.parent)
                    offenders.append(f"{where}:{kw.value.lineno} — {kw.arg}={attr}")
    assert not offenders, "без esc(): " + "; ".join(offenders)


# Статическая проверка ловит только прямое обращение к полю, поэтому
# ключевые карточки дополнительно прогоняются с враждебным названием.
HOSTILE = "Tom & Jerry <b>x</b>"


def _channel(title: str) -> ChannelReport:
    profile = ChannelProfile(
        external_id="-100123",
        title=title,
        username="demo",
        description=None,
        subscribers=12_000,
        has_photo=True,
    )
    growth = compute_growth([], period_days=30)
    engagement = compute_engagement(posts=0, reactions_total=0, subscribers=12_000)
    return ChannelReport(
        account=ConnectedAccount(
            id=1,
            user_id=1,
            platform=Platform.TELEGRAM,
            external_id="-100123",
            title=title,
        ),
        profile=profile,
        growth_7d=growth,
        growth_30d=growth,
        engagement=engagement,
        rating=score_channel(
            ChannelRatingInput(
                profile=profile,
                growth_30d=growth,
                engagement=engagement,
                posts_30d=0,
                active_days_30d=0,
                history_days=0,
            )
        ),
        posts_total=0,
        posts_30d=0,
        snapshots_count=1,
        observed_since=None,
        top_posts=[],
        latest_posts=[],
    )


@pytest.mark.parametrize("locale", ["ru", "en"])
def test_cards_escape_a_hostile_channel_title(locale: str) -> None:
    text = channel_card(_channel(HOSTILE), Translator(locale), interval_minutes=60)
    assert "Tom &amp; Jerry &lt;b&gt;x&lt;/b&gt;" in text
    assert "<b>x</b>" not in text


def test_comparison_escapes_both_sides() -> None:
    text = comparison_card(
        [],
        left_name=HOSTILE,
        right_name="<i>y</i>",
        winner="left",
        tr=Translator("ru"),
    )
    assert "<b>x</b>" not in text
    assert "<i>y</i>" not in text
    assert "&lt;i&gt;y&lt;/i&gt;" in text


def test_profile_escapes_name_username_and_bio() -> None:
    data = ProfileData(
        telegram_id=1,
        username="a&b",
        first_name="<b>Ann</b>",
        last_name=None,
        language_code="ru",
        is_premium=True,
        appearance=ProfileAppearance(has_photo=True, bio="<i>hi</i>"),
        gifts=None,
        telegram_star_rating=None,
        telegram_star_level=None,
    )
    text = profile_card(
        ProfileReport(data=data, rating=score_profile(ProfileRatingInput(data)), snapshot=None),
        Translator("ru"),
    )
    assert "<b>Ann</b>" not in text
    assert "&lt;b&gt;Ann&lt;/b&gt;" in text
    assert "a&amp;b" in text
    assert "<i>hi</i>" not in text
