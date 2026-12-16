"""Общие клавиатуры."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from socialscore.bot.keyboards.callbacks import MenuCB, NoteCB
from socialscore.locales import Translator


def back_keyboard(tr: Translator, *, section: str = "main") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=tr("common.back") if section != "main" else tr("common.back_to_menu"),
        callback_data=MenuCB(section=section).pack(),
    )
    return builder.as_markup()


def confirm_keyboard(
    tr: Translator, *, confirm_callback: str, cancel_callback: str, confirm_text: str
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text=confirm_text, callback_data=confirm_callback),
        InlineKeyboardButton(text=tr("common.cancel"), callback_data=cancel_callback),
    )
    return builder.as_markup()


def why_button(tr: Translator, code: str) -> InlineKeyboardButton:
    """Кнопка «почему нет данных» — ведёт к объяснению ограничения."""
    return InlineKeyboardButton(
        text=tr("common.why"), callback_data=NoteCB(code=code).pack()
    )
