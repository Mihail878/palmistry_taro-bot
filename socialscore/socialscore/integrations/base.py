"""Контракты источников данных.

Слой интеграций отвечает на один вопрос: «что платформа реально отдала».
Он не считает рейтинги, не рисует графики и не знает про Telegram-UI.
Благодаря этому подключение Instagram на следующем этапе сводится
к новой реализации тех же протоколов.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol, runtime_checkable

from socialscore.core.capabilities import Capability
from socialscore.db.models.account import Platform


@dataclass(frozen=True, slots=True)
class AdminCheck:
    """Результат проверки прав бота."""

    is_admin: bool
    status: str
    can_post_messages: bool | None = None
    can_change_info: bool | None = None
    can_invite_users: bool | None = None
    can_edit_messages: bool | None = None
    rights: dict[str, bool | None] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ChannelProfile:
    """Паспорт канала на момент запроса."""

    external_id: str
    title: str | None
    username: str | None
    description: str | None
    subscribers: int | None
    invite_link: str | None = None
    linked_chat_id: int | None = None
    has_visible_history: bool | None = None
    max_reaction_count: int | None = None
    available_reactions: tuple[str, ...] | None = None
    accent_color_id: int | None = None
    profile_accent_color_id: int | None = None
    emoji_status_custom_emoji_id: str | None = None
    unrestrict_boost_count: int | None = None
    has_photo: bool = False
    is_forum: bool | None = None


@dataclass(frozen=True, slots=True)
class GiftSummary:
    """Сводка по подаркам профиля."""

    total: int
    unique_total: int
    regular_total: int
    star_value: int
    """Суммарная «звёздная» стоимость обычных подарков (из Gift.star_count)."""

    rarest_name: str | None = None
    rarest_rarity_per_mille: int | None = None
    items: tuple[dict[str, object], ...] = ()


@dataclass(frozen=True, slots=True)
class ProfileAppearance:
    accent_color_id: int | None = None
    profile_accent_color_id: int | None = None
    emoji_status_custom_emoji_id: str | None = None
    emoji_status_expiration_date: datetime | None = None
    background_custom_emoji_id: str | None = None
    profile_background_custom_emoji_id: str | None = None
    has_photo: bool = False
    bio: str | None = None
    birthdate: str | None = None
    has_personal_channel: bool = False


@dataclass(frozen=True, slots=True)
class ProfileData:
    """Всё, что официально известно о личном профиле."""

    telegram_id: int
    username: str | None
    first_name: str | None
    last_name: str | None
    language_code: str | None
    is_premium: bool | None
    appearance: ProfileAppearance
    gifts: GiftSummary | None
    telegram_star_rating: int | None
    telegram_star_level: int | None
    missing: tuple[str, ...] = ()
    """Ключи метрик, которые источник не смог отдать именно сейчас."""


@runtime_checkable
class ChannelDataProvider(Protocol):
    """Источник данных о канале/сообществе."""

    platform: Platform

    async def check_admin(self, external_id: str) -> AdminCheck: ...

    async def fetch_profile(self, external_id: str) -> ChannelProfile: ...

    async def fetch_subscribers(self, external_id: str) -> int | None: ...

    def capabilities(self) -> dict[str, Capability]: ...


@runtime_checkable
class ProfileDataProvider(Protocol):
    """Источник данных о личном профиле."""

    platform: Platform

    async def fetch_profile(
        self, telegram_id: int, *, known_user: object | None = None
    ) -> ProfileData: ...

    def capabilities(self) -> dict[str, Capability]: ...
