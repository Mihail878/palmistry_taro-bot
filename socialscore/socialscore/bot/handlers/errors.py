"""Глобальная обработка ошибок.

Пользователь видит понятное сообщение, разработчик — полный стек в логах.
Технические детали в чат не утекают.
"""

from __future__ import annotations

from aiogram import Router
from aiogram.types import CallbackQuery, ErrorEvent, Message

from socialscore.core.errors import ProviderUnavailable
from socialscore.core.logging import get_logger
from socialscore.locales import Translator

router = Router(name="errors")
logger = get_logger(__name__)


@router.errors()
async def handle_error(event: ErrorEvent) -> bool:
    exception = event.exception
    update = event.update

    logger.exception(
        "handler_failed",
        error=str(exception),
        error_type=type(exception).__name__,
        update_id=getattr(update, "update_id", None),
    )

    target = update.message or (
        update.callback_query.message if update.callback_query else None
    )
    tr = Translator()

    if isinstance(exception, ProviderUnavailable):
        text = tr(exception.reason_key)
    else:
        text = tr("common.error")

    # Сообщить пользователю об ошибке — тоже сетевой вызов, и он тоже
    # может не пройти. Падать из-за этого нельзя: апдейт уже обработан.
    try:
        if isinstance(update.callback_query, CallbackQuery):
            await update.callback_query.answer(text[:200], show_alert=True)
        elif isinstance(target, Message):
            await target.answer(text)
    except Exception as notify_error:  # noqa: BLE001
        logger.warning("error_notice_failed", error=str(notify_error))

    return True
