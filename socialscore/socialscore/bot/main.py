"""Сборка и запуск бота."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramNetworkError, TelegramUnauthorizedError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import BotCommand, User
from sqlalchemy.ext.asyncio import AsyncEngine

from socialscore.bot.handlers import register_handlers
from socialscore.bot.middlewares import ContextMiddleware, ThrottlingMiddleware
from socialscore.config import Settings, get_settings
from socialscore.core.cache import build_rate_limiter
from socialscore.core.logging import get_logger, setup_logging
from socialscore.core.security import SecretBox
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


@dataclass(slots=True)
class Runtime:
    """Собранный бот со всем, что ему нужно.

    Вынесено из ``run`` отдельно, потому что запусков два — long polling
    и webhook, — а сборка у них обязана быть одна и та же.
    """

    settings: Settings
    bot: Bot
    dispatcher: Dispatcher
    collector: SnapshotCollector
    engine: AsyncEngine

    async def aclose(self) -> None:
        await self.collector.stop()
        await self.bot.session.close()
        await self.engine.dispose()
        logger.info("bot_stopped")


def check_secret_key(settings: Settings) -> None:
    """Проверить SECRET_ENCRYPTION_KEY на старте, а не при первом использовании.

    Ключ пока нужен только будущим OAuth-токенам (этап Instagram), но
    кривой ключ лучше увидеть при запуске, чем через три месяца. Частая
    беда на Windows: при копировании в .env к ключу прилипает ``\r``.
    """
    raw = settings.secret_encryption_key.get_secret_value()
    if not raw:
        logger.warning(
            "secret_key_missing",
            hint="SECRET_ENCRYPTION_KEY пуст. Телеграм-часть работает без него, "
            "но подключение внешних аккаунтов по OAuth будет недоступно.",
        )
        return
    SecretBox(raw)  # бросит ConfigurationError с понятным текстом
    logger.info("secret_key_ok")


async def build_runtime(settings: Settings | None = None) -> Runtime:
    settings = settings or get_settings()
    check_secret_key(settings)

    engine = create_engine(settings.sqlalchemy_url)
    session_factory = create_session_factory(engine)

    bot = build_bot(settings)
    storage = await build_storage(settings)
    # settings уходит в workflow_data: фильтры роутеров проверяются ДО inner-
    # middleware, поэтому иначе `IsAdmin` настроек бы не увидел.
    dp = Dispatcher(storage=storage, settings=settings)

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
    return Runtime(
        settings=settings,
        bot=bot,
        dispatcher=dp,
        collector=collector,
        engine=engine,
    )


STARTUP_RETRIES = 5
"""Сколько раз пробуем достучаться до Telegram на старте."""


async def greet(bot: Bot, *, attempts: int = STARTUP_RETRIES) -> User | None:
    """Проверить токен и сеть до запуска.

    Сеть на старте — отдельный случай. Контейнер часто поднимается раньше,
    чем появляется интернет, а ноутбук просыпается из сна с мёртвым DNS:
    выйти сразу значило бы уйти в цикл перезапусков. Поэтому сетевую
    ошибку переживаем с нарастающей паузой, а отклонённый токен — нет:
    его повторять бессмысленно, он не починится сам.

    Возвращает ``None``, если запускаться бессмысленно: тогда в логе уже
    лежит понятная причина, а не трейсбек из глубины aiogram.
    """
    delay = 1.0
    for attempt in range(1, max(attempts, 1) + 1):
        try:
            me = await bot.get_me()
        except TelegramUnauthorizedError:
            logger.error(
                "bot_token_rejected",
                hint="Telegram отклонил BOT_TOKEN. Проверьте значение в .env "
                "или получите новый токен у @BotFather.",
            )
            return None
        except TelegramNetworkError as exc:
            last = attempt >= attempts
            report = logger.error if last else logger.warning
            report(
                "telegram_unreachable",
                attempt=attempt,
                of=attempts,
                error=str(exc),
                hint="Нет сети до api.telegram.org. Проверьте доступ в интернет, "
                "DNS и настройки прокси.",
            )
            if last:
                return None
            await asyncio.sleep(delay)
            delay *= 2
            continue

        logger.info("bot_starting", username=me.username, id=me.id)
        return me
    return None


async def run() -> bool:
    """Запуск в режиме long polling. ``False`` — стартовать не удалось."""
    settings = get_settings()
    setup_logging(settings.log_level, json_output=settings.log_json)
    runtime = await build_runtime(settings)
    bot, dp = runtime.bot, runtime.dispatcher

    try:
        if await greet(bot) is None:
            return False

        await set_commands(bot)
        runtime.collector.start()

        await bot.delete_webhook(drop_pending_updates=False)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await runtime.aclose()
    return True


def main() -> None:
    """Точка входа long polling.

    Код выхода имеет значение: не сумев стартовать, процесс обязан
    завершиться ненулевым кодом. Иначе systemd с ``Restart=on-failure``
    решит, что бот отработал штатно, и после моргнувшей сети просто
    не поднимет его.
    """
    try:
        started = asyncio.run(run())
    except (KeyboardInterrupt, SystemExit):
        logger.info("shutdown_requested")
        return
    if not started:
        raise SystemExit(1)
