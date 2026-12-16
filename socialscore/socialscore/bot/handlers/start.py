"""Старт, главное меню и справка."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message

from socialscore.bot.keyboards import MenuCB, main_menu_keyboard
from socialscore.bot.keyboards.callbacks import NoteCB
from socialscore.bot.keyboards.common import back_keyboard
from socialscore.bot.ui.cards import limits_card
from socialscore.bot.ui.format import esc
from socialscore.bot.ui.render import show
from socialscore.locales import Translator
from socialscore.services import UserContext

router = Router(name="start")


def menu_text(ctx: UserContext, tr: Translator) -> str:
    return tr(
        "menu.title",
        name=esc(ctx.user.display_name),
        plan=ctx.plan.value.upper(),
        channels=ctx.channels_count,
    )


@router.message(CommandStart())
async def cmd_start(message: Message, ctx: UserContext, tr: Translator) -> None:
    await message.answer(tr("start.greeting", name=esc(ctx.user.display_name)))
    await message.answer(menu_text(ctx, tr), reply_markup=main_menu_keyboard(tr))


@router.message(Command("menu"))
async def cmd_menu(message: Message, ctx: UserContext, tr: Translator) -> None:
    await message.answer(menu_text(ctx, tr), reply_markup=main_menu_keyboard(tr))


@router.callback_query(MenuCB.filter(F.section == "main"))
async def open_menu(
    callback: CallbackQuery, ctx: UserContext, tr: Translator
) -> None:
    await show(callback, menu_text(ctx, tr), main_menu_keyboard(tr))


@router.message(Command("help"))
async def cmd_help(message: Message, tr: Translator) -> None:
    await message.answer(tr("help.card"), reply_markup=_help_keyboard(tr))


@router.callback_query(MenuCB.filter(F.section == "help"))
async def open_help(callback: CallbackQuery, tr: Translator) -> None:
    await show(callback, tr("help.card"), _help_keyboard(tr))


@router.callback_query(MenuCB.filter(F.section == "limits"))
async def open_limits(callback: CallbackQuery, tr: Translator) -> None:
    await show(callback, limits_card(tr), back_keyboard(tr, section="help"))


@router.message(Command("privacy"))
async def cmd_privacy(message: Message, tr: Translator) -> None:
    await message.answer(tr("settings.data_card"), reply_markup=back_keyboard(tr))


def _help_keyboard(tr: Translator):
    from aiogram.utils.keyboard import InlineKeyboardBuilder

    builder = InlineKeyboardBuilder()
    builder.button(
        text=tr("help.limits"), callback_data=MenuCB(section="limits").pack()
    )
    builder.button(
        text=tr("common.why"), callback_data=NoteCB(code="views").pack()
    )
    builder.button(
        text=tr("common.back_to_menu"), callback_data=MenuCB(section="main").pack()
    )
    builder.adjust(1)
    return builder.as_markup()
