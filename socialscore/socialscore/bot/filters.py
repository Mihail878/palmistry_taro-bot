"""Фильтры роутеров."""

from __future__ import annotations

from aiogram.filters import Filter
from aiogram.types import Message

from socialscore.config import Settings


class IsAdmin(Filter):
    """Пропускает только владельцев бота из ``BOT_ADMIN_IDS``.

    Если список пуст, не пропускает никого: служебная команда не должна
    открываться всем подряд только потому, что настройку забыли заполнить.
    """

    async def __call__(self, message: Message, settings: Settings) -> bool:
        user = message.from_user
        if user is None:
            return False
        return user.id in set(settings.bot_admin_ids)


__all__ = ["IsAdmin"]
