"""Регистрация всех роутеров бота."""

from aiogram import Dispatcher

from socialscore.bot.handlers import (
    admin,
    channels,
    collectors,
    compare,
    errors,
    history,
    notes,
    pro,
    profile,
    rating,
    settings,
    start,
)


def register_handlers(dp: Dispatcher) -> None:
    """Порядок важен: системные апдейты раньше пользовательских сценариев."""
    dp.include_router(errors.router)
    dp.include_router(collectors.router)
    dp.include_router(admin.router)
    dp.include_router(start.router)
    dp.include_router(channels.router)
    dp.include_router(profile.router)
    dp.include_router(rating.router)
    dp.include_router(compare.router)
    dp.include_router(history.router)
    dp.include_router(pro.router)
    dp.include_router(settings.router)
    dp.include_router(notes.router)


__all__ = ["register_handlers"]
