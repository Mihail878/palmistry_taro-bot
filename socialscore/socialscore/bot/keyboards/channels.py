"""Клавиатуры раздела каналов."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from socialscore.bot.keyboards.callbacks import ChannelCB, MenuCB
from socialscore.bot.keyboards.common import why_button
from socialscore.db.models import ConnectedAccount
from socialscore.locales import Translator


def channels_empty_keyboard(tr: Translator) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=tr("channels.add"), callback_data=ChannelCB(action="add").pack())
    builder.button(
        text=tr("common.back_to_menu"), callback_data=MenuCB(section="main").pack()
    )
    builder.adjust(1)
    return builder.as_markup()


def channel_list_keyboard(
    accounts: list[ConnectedAccount], tr: Translator, *, can_add: bool
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for account in accounts:
        mark = "" if account.bot_is_admin else "⚠️ "
        builder.button(
            text=f"{mark}{account.public_name}",
            callback_data=ChannelCB(action="open", account_id=account.id).pack(),
        )
    if can_add:
        builder.button(
            text=tr("channels.add"), callback_data=ChannelCB(action="add").pack()
        )
    builder.button(
        text=tr("common.back_to_menu"), callback_data=MenuCB(section="main").pack()
    )
    builder.adjust(1)
    return builder.as_markup()


def channel_actions_keyboard(
    account_id: int,
    tr: Translator,
    *,
    show_activity_chart: bool,
    show_export: bool = False,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text=tr("channels.chart_subs"),
            callback_data=ChannelCB(action="subs", account_id=account_id).pack(),
        )
    )
    if show_activity_chart:
        builder.row(
            InlineKeyboardButton(
                text=tr("channels.chart_posts"),
                callback_data=ChannelCB(action="acts", account_id=account_id).pack(),
            )
        )
    if show_export:
        builder.row(
            InlineKeyboardButton(
                text=tr("channels.export"),
                callback_data=ChannelCB(action="csv", account_id=account_id).pack(),
            )
        )
    builder.row(
        InlineKeyboardButton(
            text=tr("channels.top_posts"),
            callback_data=ChannelCB(action="top", account_id=account_id).pack(),
        )
    )
    builder.row(why_button(tr, "views"))
    builder.row(
        InlineKeyboardButton(
            text=tr("common.refresh"),
            callback_data=ChannelCB(action="open", account_id=account_id).pack(),
        ),
        InlineKeyboardButton(
            text=tr("channels.remove"),
            callback_data=ChannelCB(action="rm", account_id=account_id).pack(),
        ),
    )
    builder.row(
        InlineKeyboardButton(
            text=tr("common.back"), callback_data=ChannelCB(action="list").pack()
        )
    )
    return builder.as_markup()
