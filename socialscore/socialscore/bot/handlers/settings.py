"""Раздел «Настройки»."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.bot.keyboards import MenuCB, SettingsCB
from socialscore.bot.keyboards.common import confirm_keyboard
from socialscore.bot.ui.cards import my_data_card
from socialscore.bot.ui.render import show
from socialscore.locales import Translator
from socialscore.services import UserContext, UserService

router = Router(name="settings")

LANGUAGE_TITLES = {"ru": "Русский", "en": "English"}


@router.callback_query(MenuCB.filter(F.section == "settings"))
@router.callback_query(SettingsCB.filter(F.action == "card"))
async def settings_card(
    callback: CallbackQuery, ctx: UserContext, tr: Translator
) -> None:
    await show(callback, _text(ctx, tr), _keyboard(ctx, tr))


@router.callback_query(SettingsCB.filter(F.action == "lang"))
async def toggle_language(
    callback: CallbackQuery,
    session: AsyncSession,
    ctx: UserContext,
    user_service: UserService,
    tr: Translator,
) -> None:
    new_locale = tr.other_locale()
    await user_service.users.set_locale(ctx.user, new_locale)
    new_tr = Translator(new_locale)
    await callback.answer(new_tr("settings.language_saved"))
    refreshed = await user_service.context(ctx.user)
    await show(callback, _text(refreshed, new_tr), _keyboard(refreshed, new_tr))


@router.callback_query(SettingsCB.filter(F.action == "notify"))
async def toggle_notifications(
    callback: CallbackQuery,
    ctx: UserContext,
    user_service: UserService,
    tr: Translator,
) -> None:
    await user_service.users.set_notifications(
        ctx.user, not ctx.user.notifications_enabled
    )
    await callback.answer(tr("settings.notifications_saved"))
    refreshed = await user_service.context(ctx.user)
    await show(callback, _text(refreshed, tr), _keyboard(refreshed, tr))


@router.callback_query(SettingsCB.filter(F.action == "data"))
async def data_card(
    callback: CallbackQuery,
    ctx: UserContext,
    user_service: UserService,
    tr: Translator,
) -> None:
    summary = await user_service.data_summary(ctx.user)
    builder = InlineKeyboardBuilder()
    builder.button(
        text=tr("settings.delete"), callback_data=SettingsCB(action="delete").pack()
    )
    builder.button(
        text=tr("common.back"), callback_data=SettingsCB(action="card").pack()
    )
    builder.adjust(1)
    await show(callback, my_data_card(summary, tr), builder.as_markup())


@router.callback_query(SettingsCB.filter(F.action == "delete"))
async def confirm_delete(callback: CallbackQuery, tr: Translator) -> None:
    await show(
        callback,
        tr("settings.delete_confirm"),
        confirm_keyboard(
            tr,
            confirm_callback=SettingsCB(action="delete_ok").pack(),
            cancel_callback=SettingsCB(action="card").pack(),
            confirm_text=tr("settings.delete"),
        ),
    )


@router.callback_query(SettingsCB.filter(F.action == "delete_ok"))
async def do_delete(
    callback: CallbackQuery,
    ctx: UserContext,
    user_service: UserService,
    tr: Translator,
) -> None:
    await user_service.delete_everything(ctx.user)
    await show(callback, tr("settings.deleted"), None)


def _text(ctx: UserContext, tr: Translator) -> str:
    return tr(
        "settings.title",
        language=LANGUAGE_TITLES.get(ctx.locale, ctx.locale),
        notifications=tr("common.yes") if ctx.user.notifications_enabled else tr("common.no"),
        channels=ctx.channels_count,
    )


def _keyboard(ctx: UserContext, tr: Translator):
    builder = InlineKeyboardBuilder()
    builder.button(
        text=tr("settings.language", value=LANGUAGE_TITLES.get(tr.other_locale(), "")),
        callback_data=SettingsCB(action="lang").pack(),
    )
    builder.button(
        text=tr(
            "settings.notifications_on"
            if ctx.user.notifications_enabled
            else "settings.notifications_off"
        ),
        callback_data=SettingsCB(action="notify").pack(),
    )
    builder.button(
        text=tr("settings.data"), callback_data=SettingsCB(action="data").pack()
    )
    builder.button(
        text=tr("common.back_to_menu"), callback_data=MenuCB(section="main").pack()
    )
    builder.adjust(1)
    return builder.as_markup()

