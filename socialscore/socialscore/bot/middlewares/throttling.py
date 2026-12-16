"""Ограничение частоты запросов.

Защищает и бота, и лимиты Telegram Bot API: один пользователь
не может выжать все запросы на себя.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, TelegramObject, User

from socialscore.core.cache import RateLimiter
from socialscore.locales import Translator


class ThrottlingMiddleware(BaseMiddleware):
    def __init__(self, limiter: RateLimiter, *, limit: int, window_seconds: int) -> None:
        self._limiter = limiter
        self._limit = limit
        self._window = window_seconds

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        tg_user: User | None = data.get("event_from_user")
        if tg_user is None:
            return await handler(event, data)

        allowed = await self._limiter.hit(
            f"user:{tg_user.id}", limit=self._limit, window_seconds=self._window
        )
        if allowed:
            return await handler(event, data)

        tr: Translator = data.get("tr") or Translator()
        if isinstance(event, CallbackQuery):
            await event.answer(tr("common.rate_limited"), show_alert=False)
        return None
