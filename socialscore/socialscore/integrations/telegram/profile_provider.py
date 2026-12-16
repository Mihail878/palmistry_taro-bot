"""Данные личного профиля через официальный Telegram Bot API.

Важное ограничение, которое мы не скрываем от пользователя:
Bot API не позволяет получить профиль произвольного человека по @username.
Бот видит только тех, кто сам ему написал, либо автора пересланного
сообщения, если тот не скрыл ссылку на свой аккаунт.

Что доступно официально:
  * User из апдейта — id, имя, username, язык, is_premium;
  * getChat(user_id) → ChatFullInfo — bio, birthdate, оформление профиля,
    эмодзи-статус, официальный рейтинг Telegram (траты Stars);
  * getUserGifts(user_id) → OwnedGifts — подарки, которые пользователь
    выставил в профиль, включая коллекционные и их редкость.
"""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import User as TgUser

from socialscore.core.capabilities import PROFILE_CAPABILITIES, Capability
from socialscore.core.logging import get_logger
from socialscore.db.models.account import Platform
from socialscore.integrations.base import GiftSummary, ProfileAppearance, ProfileData

logger = get_logger(__name__)


class TelegramProfileProvider:
    """Реализация ProfileDataProvider поверх aiogram."""

    platform = Platform.TELEGRAM

    def __init__(self, bot: Bot) -> None:
        self._bot = bot

    async def fetch_profile(
        self, telegram_id: int, *, known_user: TgUser | None = None
    ) -> ProfileData:
        """Собирает профиль. ``known_user`` — объект User из апдейта."""
        missing: list[str] = []

        chat = None
        try:
            chat = await self._bot.get_chat(telegram_id)
        except TelegramBadRequest as exc:
            # Типично для пользователя, который не начинал диалог с ботом.
            logger.info("profile_chat_unavailable", user_id=telegram_id, error=str(exc))
            missing.extend(["bio", "birthdate", "appearance", "telegram_rating"])
        except TelegramAPIError as exc:  # pragma: no cover
            logger.warning("profile_chat_failed", user_id=telegram_id, error=str(exc))
            missing.extend(["bio", "birthdate", "appearance", "telegram_rating"])

        appearance = self._build_appearance(chat)
        gifts = await self._fetch_gifts(telegram_id)
        if gifts is None:
            missing.append("gifts")

        rating = getattr(chat, "rating", None) if chat is not None else None

        return ProfileData(
            telegram_id=telegram_id,
            username=(known_user.username if known_user else None)
            or getattr(chat, "username", None),
            first_name=(known_user.first_name if known_user else None)
            or getattr(chat, "first_name", None),
            last_name=(known_user.last_name if known_user else None)
            or getattr(chat, "last_name", None),
            language_code=known_user.language_code if known_user else None,
            is_premium=known_user.is_premium if known_user else None,
            appearance=appearance,
            gifts=gifts,
            telegram_star_rating=getattr(rating, "rating", None),
            telegram_star_level=getattr(rating, "level", None),
            missing=tuple(missing),
        )

    # ── подарки ──────────────────────────────────────────────────────
    async def _fetch_gifts(self, telegram_id: int) -> GiftSummary | None:
        """Подарки, выставленные в профиль. None — если метод недоступен."""
        try:
            owned = await self._bot.get_user_gifts(user_id=telegram_id, limit=100)
        except (TelegramAPIError, AttributeError) as exc:
            logger.info("gifts_unavailable", user_id=telegram_id, error=str(exc))
            return None

        unique_total = 0
        regular_total = 0
        star_value = 0
        rarest_name: str | None = None
        rarest_rarity: int | None = None
        items: list[dict[str, object]] = []

        for owned_gift in owned.gifts:
            if owned_gift.type == "unique":
                unique_total += 1
                unique = owned_gift.gift
                model = getattr(unique, "model", None)
                rarity = getattr(model, "rarity_per_mille", None)
                name = getattr(unique, "name", None) or getattr(unique, "base_name", None)
                if rarity is not None and (rarest_rarity is None or rarity < rarest_rarity):
                    rarest_rarity, rarest_name = rarity, name
                items.append(
                    {
                        "kind": "unique",
                        "name": name,
                        "number": getattr(unique, "number", None),
                        "model": getattr(model, "name", None),
                        "rarity_per_mille": rarity,
                        "backdrop": getattr(
                            getattr(unique, "backdrop", None), "name", None
                        ),
                    }
                )
            else:
                regular_total += 1
                gift = owned_gift.gift
                stars = getattr(gift, "star_count", None) or 0
                star_value += int(stars)
                items.append(
                    {
                        "kind": "regular",
                        "star_count": stars,
                        "total_count": getattr(gift, "total_count", None),
                        "remaining_count": getattr(gift, "remaining_count", None),
                    }
                )

        return GiftSummary(
            total=owned.total_count,
            unique_total=unique_total,
            regular_total=regular_total,
            star_value=star_value,
            rarest_name=rarest_name,
            rarest_rarity_per_mille=rarest_rarity,
            items=tuple(items),
        )

    # ── оформление ───────────────────────────────────────────────────
    @staticmethod
    def _build_appearance(chat: object | None) -> ProfileAppearance:
        if chat is None:
            return ProfileAppearance()
        expiration = getattr(chat, "emoji_status_expiration_date", None)
        if isinstance(expiration, int):
            expiration = datetime.fromtimestamp(expiration, tz=UTC)
        birthdate = getattr(chat, "birthdate", None)
        birthdate_text = None
        if birthdate is not None:
            day = getattr(birthdate, "day", None)
            month = getattr(birthdate, "month", None)
            year = getattr(birthdate, "year", None)
            if day and month:
                birthdate_text = f"{day:02d}.{month:02d}" + (f".{year}" if year else "")
        return ProfileAppearance(
            accent_color_id=getattr(chat, "accent_color_id", None),
            profile_accent_color_id=getattr(chat, "profile_accent_color_id", None),
            emoji_status_custom_emoji_id=getattr(
                chat, "emoji_status_custom_emoji_id", None
            ),
            emoji_status_expiration_date=expiration,
            background_custom_emoji_id=getattr(chat, "background_custom_emoji_id", None),
            profile_background_custom_emoji_id=getattr(
                chat, "profile_background_custom_emoji_id", None
            ),
            has_photo=getattr(chat, "photo", None) is not None,
            bio=getattr(chat, "bio", None),
            birthdate=birthdate_text,
            has_personal_channel=getattr(chat, "personal_chat", None) is not None,
        )

    def capabilities(self) -> dict[str, Capability]:
        return PROFILE_CAPABILITIES
