"""FastAPI-приложение для режима webhook.

Зачем вообще два режима:

* long polling — бот сам опрашивает Telegram. Ничего не нужно, кроме
  исходящего интернета, поэтому это режим по умолчанию.
* webhook — Telegram сам шлёт апдейты к нам. Быстрее и дешевле, но требует
  публичный https-адрес.

Сборка бота в обоих режимах одна и та же (:func:`build_runtime`), меняется
только способ доставки апдейтов.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from aiogram.types import Update
from fastapi import FastAPI, Header, HTTPException, Request, Response, status
from sqlalchemy import text

from socialscore.bot.main import Runtime, build_runtime, greet, set_commands
from socialscore.config import Settings, get_settings
from socialscore.core.logging import get_logger, setup_logging
from socialscore.core.security import constant_time_equals, webhook_secret_from_token

logger = get_logger(__name__)

SECRET_HEADER = "X-Telegram-Bot-Api-Secret-Token"


def _secret(settings: Settings) -> str:
    return webhook_secret_from_token(settings.bot_token.get_secret_value())


async def _start(app: FastAPI, settings: Settings) -> Runtime:
    runtime = await build_runtime(settings)
    app.state.runtime = runtime

    if await greet(runtime.bot) is None:
        # Токен не приняли — приложение всё равно поднимаем, чтобы /healthz
        # честно ответил 503, а не чтобы контейнер падал в рестарт-луп.
        app.state.ready = False
        return runtime

    await set_commands(runtime.bot)
    await runtime.bot.set_webhook(
        url=settings.webhook_endpoint,
        secret_token=_secret(settings),
        allowed_updates=runtime.dispatcher.resolve_used_update_types(),
        drop_pending_updates=False,
    )
    logger.info("webhook_registered", url=settings.webhook_endpoint)
    runtime.collector.start()
    app.state.ready = True
    return runtime


def build_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings.log_level, json_output=settings.log_json)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        runtime = await _start(app, settings)
        try:
            yield
        finally:
            await runtime.aclose()

    app = FastAPI(
        title="SocialScore",
        version="1.0.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.ready = False

    @app.get("/healthz")
    async def healthz() -> Response:
        """Живость для docker/k8s: отвечает 200, только если БД отвечает."""
        runtime: Runtime | None = getattr(app.state, "runtime", None)
        if runtime is None or not app.state.ready:
            return Response(
                content='{"status":"starting"}',
                media_type="application/json",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        try:
            async with runtime.engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        except Exception as exc:  # noqa: BLE001 - наружу уходит только статус
            logger.warning("healthz_db_down", error=str(exc))
            return Response(
                content='{"status":"db_unavailable"}',
                media_type="application/json",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(content='{"status":"ok"}', media_type="application/json")

    @app.post(settings.webhook_path)
    async def telegram_webhook(
        request: Request,
        secret_token: str = Header(default="", alias=SECRET_HEADER),
    ) -> Response:
        if not constant_time_equals(secret_token, _secret(settings)):
            # Адрес webhook'а можно угадать, секрет — нет. Без него это не Telegram.
            logger.warning(
                "webhook_bad_secret",
                client=request.client.host if request.client else "?",
            )
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")

        runtime: Runtime | None = getattr(request.app.state, "runtime", None)
        if runtime is None:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="starting")

        payload: Any = await request.json()
        update = Update.model_validate(payload, context={"bot": runtime.bot})
        # feed_update сам ловит исключения хендлеров (errors.router), поэтому
        # Telegram всегда получает 200 и не ретраит один и тот же апдейт вечно.
        await runtime.dispatcher.feed_update(runtime.bot, update)
        return Response(status_code=status.HTTP_200_OK)

    return app


__all__ = ["SECRET_HEADER", "build_app"]
