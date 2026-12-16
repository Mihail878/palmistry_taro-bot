"""Сборка и запуск бота."""

from __future__ import annotations

import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramNetworkError, TelegramUnauthorizedError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import BotCommand

from socialscore.bot.handlers import register_handlers
from socialscore.bot.middlewares import ContextMiddleware, ThrottlingMiddleware
from socialscore.config import Settings, get_settings
from socialscore.core.cache import build_rate_limiter
from socialscore.core.logging import get_logger, setup_logging
from socialscore.db.session import create_engine, create_session_factory
from socialscore.integrations.telegram import TelegramChannelProvider
from socialscore.locales import t
from socialscore.services import SnapshotCollector

logger = get_logger(__name__)

COMMANDS: tuple[tuple[str, str], ...] = (
    ("start", "app.tagline"),
    ("menu", "cmd.menu"),
    ("help", "cmd.help"),
    ("privacy", "cmd.privacy"),
)


def build_bot(settings: Settings) -> Bot:
    return Bot(
        token=settings.bot_token.get_secret_value(),
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML,
            link_preview_is_disabled=True,
        ),
    )


async def build_storage(settings: Settings):
    """FSM в Redis, если он доступен; иначе — в памяти процесса."""
    try:
        storage = RedisStorage.from_url(settings.redis_dsn)
        await storage.redis.ping()
    except Exception as exc:  # noqa: BLE001
        logger.warning("fsm_storage_fallback_memory", error=str(exc))
        return MemoryStorage()
    logger.info("fsm_storage_redis")
    return storage


async def set_commands(bot: Bot) -> None:
    """Меню команд в клиенте Telegram, на языке по умолчанию."""
    await bot.set_my_commands(
        [
            BotCommand(command=command, description=t(key))
            for command, key in COMMANDS
        ]
    )


async def run() -> None:
    settings = get_settings()
    setup_logging(settings.log_level, json_output=settings.log_json)

    engine = create_engine(settings.sqlalchemy_url)
    session_factory = create_session_factory(engine)

    bot = build_bot(settings)
    storage = await build_storage(settings)
    dp = Dispatcher(storage=storage)

    limiter = await build_rate_limiter(settings.redis_dsn)
    throttling = ThrottlingMiddleware(
        limiter,
        limit=settings.rate_limit_messages,
        window_seconds=settings.rate_limit_window_seconds,
    )
    context = ContextMiddleware(session_factory, settings)

    for observer in (dp.message, dp.callback_query):
        observer.middleware(throttling)
    for observer in (
        dp.message,
        dp.callback_query,
        dp.channel_post,
        dp.message_reaction_count,
        dp.my_chat_member,
        dp.pre_checkout_query,
    ):
        observer.middleware(context)

    register_handlers(dp)

    collector = SnapshotCollector(
        session_factory, TelegramChannelProvider(bot), settings, bot=bot
    )

    try:
        try:
            me = await bot.get_me()
        except TelegramUnauthorizedError:
            logger.error(
                "bot_token_rejected",
                hint="Telegram отклонил BOT_TOKEN. Проверьте значение в .env "
                "или получите новый токен у @BotFather.",
            )
            return
        except TelegramNetworkError as exc:
            logger.error(
                "telegram_unreachable",
                error=str(exc),
                hint="Нет сети до api.telegram.org. Проверьте доступ в интернет, "
                "DNS и настройки прокси.",
            )
            return

        logger.info("bot_starting", username=me.username, id=me.id)
        await set_commands(bot)
        collector.start()

        await bot.delete_webhook(drop_pending_updates=False)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await collector.stop()
        await bot.session.close()
        await engine.dispose()
        logger.info("bot_stopped")


def main() -> None:
    try:
        asyncio.run(run())
    except (KeyboardInterrupt, SystemExit):
        logger.info("shutdown_requested")
