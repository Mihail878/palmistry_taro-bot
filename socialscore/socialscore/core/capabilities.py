"""Реестр доступности метрик.

Главный принцип проекта: ни одна цифра не выдумывается.
Если источник не отдаёт метрику — UI показывает «нет данных» и причину,
а не ноль и не случайное число.

Каждая метрика описана один раз здесь; хендлеры и сервисы только читают реестр.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Availability(StrEnum):
    """Почему метрика есть или её нет."""

    AVAILABLE = "available"
    """Источник отдаёт значение прямо сейчас."""

    COLLECTING = "collecting"
    """Источник отдаёт, но нужна история: считаем с момента подключения канала."""

    NEEDS_RIGHTS = "needs_rights"
    """Нужно добавить бота администратором / выдать право."""

    NEEDS_BUSINESS = "needs_business"
    """Нужно подключить аккаунт к боту через Telegram Business."""

    UNAVAILABLE_API = "unavailable_api"
    """Bot API принципиально не отдаёт эти данные. Есть законная альтернатива."""

    PRO_ONLY = "pro_only"
    """Технически доступно, закрыто тарифом."""


@dataclass(frozen=True, slots=True)
class Capability:
    """Описание одной метрики."""

    key: str
    """Машинный ключ, он же ключ локализации названия: ``cap.<key>``."""

    availability: Availability
    source: str
    """Человекочитаемый источник: метод API или «собственные срезы»."""

    note_key: str | None = None
    """Ключ локализации с объяснением ограничения."""

    alternative_key: str | None = None
    """Ключ локализации с законным способом получить метрику."""

    @property
    def is_present(self) -> bool:
        """Можно ли вообще получить значение в этой сборке."""
        return self.availability in (
            Availability.AVAILABLE,
            Availability.COLLECTING,
        )


def _cap(
    key: str,
    availability: Availability,
    source: str,
    note_key: str | None = None,
    alternative_key: str | None = None,
) -> Capability:
    return Capability(
        key=key,
        availability=availability,
        source=source,
        note_key=note_key,
        alternative_key=alternative_key,
    )


# ── Каналы ─────────────────────────────────────────────────────────────
# Что реально отдаёт Telegram Bot API боту-администратору канала.
CHANNEL_CAPABILITIES: dict[str, Capability] = {
    "subscribers": _cap(
        "subscribers", Availability.AVAILABLE, "getChatMemberCount"
    ),
    "subscriber_growth": _cap(
        "subscriber_growth",
        Availability.COLLECTING,
        "собственные срезы getChatMemberCount",
        note_key="note.growth_needs_history",
    ),
    "posts": _cap(
        "posts",
        Availability.COLLECTING,
        "обновления channel_post",
        note_key="note.posts_since_connect",
    ),
    "reactions": _cap(
        "reactions",
        Availability.COLLECTING,
        "обновления message_reaction_count",
        note_key="note.reactions_since_connect",
    ),
    "views": _cap(
        "views",
        Availability.UNAVAILABLE_API,
        "—",
        note_key="note.views_unavailable",
        alternative_key="alt.views",
    ),
    "avg_views": _cap(
        "avg_views",
        Availability.UNAVAILABLE_API,
        "—",
        note_key="note.views_unavailable",
        alternative_key="alt.views",
    ),
    "forwards": _cap(
        "forwards",
        Availability.UNAVAILABLE_API,
        "—",
        note_key="note.forwards_unavailable",
        alternative_key="alt.forwards",
    ),
    "boosts": _cap(
        "boosts",
        Availability.AVAILABLE,
        "ChatFullInfo.unrestrict_boost_count / getUserChatBoosts",
        note_key="note.boosts_partial",
    ),
}

# ── Личные профили ─────────────────────────────────────────────────────
# Анализ возможен только для пользователя, который сам обратился к боту,
# либо для автора пересланного сообщения с открытым профилем.
PROFILE_CAPABILITIES: dict[str, Capability] = {
    "identity": _cap("identity", Availability.AVAILABLE, "User (апдейт от пользователя)"),
    "premium": _cap("premium", Availability.AVAILABLE, "User.is_premium"),
    "bio": _cap("bio", Availability.AVAILABLE, "getChat → ChatFullInfo.bio"),
    "birthdate": _cap(
        "birthdate",
        Availability.AVAILABLE,
        "getChat → ChatFullInfo.birthdate",
        note_key="note.birthdate_optional",
    ),
    "appearance": _cap(
        "appearance",
        Availability.AVAILABLE,
        "getChat → accent_color_id, profile_accent_color_id, emoji_status_custom_emoji_id",
    ),
    "gifts": _cap(
        "gifts",
        Availability.AVAILABLE,
        "getUserGifts",
        note_key="note.gifts_public_only",
    ),
    "telegram_rating": _cap(
        "telegram_rating",
        Availability.AVAILABLE,
        "getChat → ChatFullInfo.rating",
        note_key="note.telegram_rating_official",
    ),
    "third_party_lookup": _cap(
        "third_party_lookup",
        Availability.UNAVAILABLE_API,
        "—",
        note_key="note.third_party_unavailable",
        alternative_key="alt.third_party",
    ),
}


def channel_capability(key: str) -> Capability:
    return CHANNEL_CAPABILITIES[key]


def profile_capability(key: str) -> Capability:
    return PROFILE_CAPABILITIES[key]


def available_channel_metrics() -> tuple[str, ...]:
    """Метрики каналов, которые действительно можно получить."""
    return tuple(k for k, c in CHANNEL_CAPABILITIES.items() if c.is_present)


def unavailable_channel_metrics() -> tuple[str, ...]:
    return tuple(k for k, c in CHANNEL_CAPABILITIES.items() if not c.is_present)
