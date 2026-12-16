"""Главное меню SocialScore."""

from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from socialscore.bot.keyboards.callbacks import MenuCB
from socialscore.locales import Translator

MENU_SECTIONS: tuple[tuple[str, str], ...] = (
    ("channels", "menu.channels"),
    ("profile", "menu.profile"),
    ("rating", "menu.rating"),
    ("compare", "menu.compare"),
    ("history", "menu.history"),
    ("pro", "menu.pro"),
    ("settings", "menu.settings"),
    ("help", "menu.help"),
)


def main_menu_keyboard(tr: Translator) -> InlineKeyboardMarkup:
    """Каждая кнопка ведёт в реализованный раздел — пустышек в меню нет."""
    builder = InlineKeyboardBuilder()
    for section, key in MENU_SECTIONS:
        builder.button(text=tr(key), callback_data=MenuCB(section=section).pack())
    builder.adjust(1, 1, 2, 1, 2, 1)
    return builder.as_markup()
