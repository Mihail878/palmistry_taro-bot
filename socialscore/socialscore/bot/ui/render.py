"""Помощники отправки: один и тот же экран из команды и из callback."""

from __future__ import annotations

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardMarkup,
    Message,
)


async def show(
    event: Message | CallbackQuery,
    text: str,
    markup: InlineKeyboardMarkup | None = None,
) -> None:
    """Показывает экран: правит сообщение для callback, отправляет новое для команды."""
    if isinstance(event, CallbackQuery):
        message = event.message
        if message is None:  # pragma: no cover - сообщение слишком старое
            await event.answer()
            return
        try:
            if message.photo or message.document:
                # Сообщение с картинкой текстом не заменить — шлём новое.
                await message.answer(text, reply_markup=markup)
            else:
                await message.edit_text(text, reply_markup=markup)
        except TelegramBadRequest as exc:
            if "message is not modified" not in str(exc):
                await message.answer(text, reply_markup=markup)
        await event.answer()
        return
    await event.answer(text, reply_markup=markup)


async def send_chart(
    event: Message | CallbackQuery,
    png: bytes,
    *,
    filename: str,
    caption: str,
    markup: InlineKeyboardMarkup | None = None,
) -> None:
    message = event.message if isinstance(event, CallbackQuery) else event
    if message is None:  # pragma: no cover
        return
    await message.answer_photo(
        BufferedInputFile(png, filename=filename),
        caption=caption,
        reply_markup=markup,
    )
    if isinstance(event, CallbackQuery):
        await event.answer()


async def send_document(
    event: Message | CallbackQuery,
    payload: bytes,
    *,
    filename: str,
    caption: str,
    markup: InlineKeyboardMarkup | None = None,
) -> None:
    message = event.message if isinstance(event, CallbackQuery) else event
    if message is None:  # pragma: no cover - сообщение слишком старое
        return
    await message.answer_document(
        BufferedInputFile(payload, filename=filename),
        caption=caption,
        reply_markup=markup,
    )
    if isinstance(event, CallbackQuery):
        await event.answer()
