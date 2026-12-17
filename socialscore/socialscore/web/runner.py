"""Запуск webhook-режима под uvicorn.

Модуль называется ``runner``, а не ``serve``: иначе имя подмодуля и имя
функции совпали бы, и ``socialscore.web.serve`` означало бы то одно, то
другое в зависимости от порядка импортов.
"""

from __future__ import annotations

import uvicorn

from socialscore.config import Settings, get_settings
from socialscore.core.logging import get_logger
from socialscore.web.app import build_app

logger = get_logger(__name__)


def serve(settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    if not settings.webhook_enabled:
        raise RuntimeError(
            "WEBHOOK_URL пуст — webhook-режим запускать нечем. "
            "Либо задайте адрес, либо запускайте long polling."
        )
    logger.info(
        "web_starting",
        host=settings.web_host,
        port=settings.web_port,
        path=settings.webhook_path,
    )
    uvicorn.run(
        build_app(settings),
        host=settings.web_host,
        port=settings.web_port,
        log_config=None,  # логи уже настроены structlog'ом
        access_log=False,
    )


__all__ = ["serve"]
