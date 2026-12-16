"""Рейтинг личного профиля.

Считается только по данным, которые официально отдал Bot API
об этом конкретном пользователе.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from socialscore.integrations.base import ProfileData
from socialscore.ratings.engine import Component, RatingResult, score_components


@dataclass(frozen=True, slots=True)
class ProfileRatingInput:
    profile: ProfileData


def _identity(data: ProfileRatingInput) -> float | None:
    profile = data.profile
    checks = [
        bool(profile.username),
        bool(profile.first_name),
        bool(profile.appearance.bio),
        bool(profile.appearance.birthdate),
    ]
    return sum(checks) / len(checks)


def _premium(data: ProfileRatingInput) -> float | None:
    if data.profile.is_premium is None:
        return None
    return 1.0 if data.profile.is_premium else 0.0


def _appearance(data: ProfileRatingInput) -> float | None:
    appearance = data.profile.appearance
    if "appearance" in data.profile.missing:
        return None
    checks = [
        appearance.has_photo,
        appearance.accent_color_id is not None,
        appearance.profile_accent_color_id is not None,
        appearance.emoji_status_custom_emoji_id is not None,
        appearance.profile_background_custom_emoji_id is not None,
        appearance.has_personal_channel,
    ]
    return sum(checks) / len(checks)


def _gifts(data: ProfileRatingInput) -> float | None:
    """Коллекция подарков: количество + редкость коллекционных."""
    gifts = data.profile.gifts
    if gifts is None:
        return None
    if gifts.total == 0:
        return 0.0
    # Количество: 1 подарок → ~0.2, 50 и больше → 1.0 (лог-шкала).
    quantity = min(1.0, math.log10(gifts.total + 1) / math.log10(51))
    # Редкость: 1 ‰ (один на тысячу) → 1.0, 300 ‰ → ~0.0.
    rarity = 0.0
    if gifts.rarest_rarity_per_mille:
        rarity = max(0.0, min(1.0, 1.0 - (gifts.rarest_rarity_per_mille - 1) / 299))
    collectible_share = gifts.unique_total / gifts.total if gifts.total else 0.0
    return max(0.0, min(1.0, 0.5 * quantity + 0.3 * rarity + 0.2 * collectible_share))


def _telegram_rating(data: ProfileRatingInput) -> float | None:
    """Официальный уровень Telegram по тратам Stars (ChatFullInfo.rating).

    Это данные Telegram, а не наша оценка — они лишь одна из компонент.
    """
    level = data.profile.telegram_star_level
    if level is None:
        return None
    return max(0.0, min(1.0, level / 50.0))


PROFILE_COMPONENTS: list[Component] = [
    Component("identity", 20, _identity),
    Component("appearance", 20, _appearance),
    Component("gifts", 30, _gifts),
    Component("telegram_rating", 20, _telegram_rating),
    Component("premium", 10, _premium),
]


def score_profile(data: ProfileRatingInput) -> RatingResult:
    return score_components(PROFILE_COMPONENTS, data)
