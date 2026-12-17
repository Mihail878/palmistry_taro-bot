"""Сессия БД, пользователь и переводчик для каждого апдейта.

Одна транзакция на апдейт: хендлер работает с согласованным срезом
данных, при исключении всё откатывается.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from socialscore.config import Settings
from socialscore.locales import Translator
from socialscore.services import UserService


class ContextMiddleware(BaseMiddleware):
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
    ) -> None:
        self._factory = session_factory
        self._settings = settings

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        tg_user: User | None = data.get("event_from_user")

        async with self._factory() as session:
            data["session"] = session
            # Диспетчер кладёт settings в workflow_data (их видят и фильтры),
            # поэтому здесь только страховка: не перетираем то, что уже есть.
            data.setdefault("settings", self._settings)

            if tg_user is not None and not tg_user.is_bot:
                user_service = UserService(session, self._settings)
                context = await user_service.context_for(tg_user)
                data["user_service"] = user_service
                data["ctx"] = context
                data["tr"] = Translator(context.locale)
            else:
                data["tr"] = Translator(self._settings.default_locale)

            try:
                result = await handler(event, data)
            except Exception:
                await session.rollback()
                raise
            await session.commit()
            return result
