"""Раздел «Анализ профиля»."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.bot.keyboards import MenuCB, ProfileCB
from socialscore.bot.keyboards.callbacks import NoteCB
from socialscore.bot.ui.cards import profile_card, rating_breakdown
from socialscore.bot.ui.render import show
from socialscore.integrations.telegram import TelegramProfileProvider
from socialscore.locales import Translator
from socialscore.services import ProfileService, UserContext

router = Router(name="profile")


@router.callback_query(MenuCB.filter(F.section == "profile"))
@router.callback_query(ProfileCB.filter(F.action == "intro"))
async def intro(callback: CallbackQuery, tr: Translator) -> None:
    await show(callback, tr("profile.intro"), _intro_keyboard(tr))


@router.callback_query(ProfileCB.filter(F.action == "me"))
async def analyze_me(
    callback: CallbackQuery, session: AsyncSession, ctx: UserContext, tr: Translator
) -> None:
    await callback.answer(tr("common.loading"))
    service = ProfileService(session, TelegramProfileProvider(callback.bot))
    report = await service.analyze(
        ctx.user.telegram_id,
        known_user=callback.from_user,
        requested_by_user_id=ctx.user.id,
    )
    await show(
        callback,
        profile_card(report, tr),
        _result_keyboard(tr, target_id=ctx.user.telegram_id),
    )


@router.callback_query(ProfileCB.filter(F.action == "breakdown"))
async def breakdown(
    callback: CallbackQuery,
    callback_data: ProfileCB,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
) -> None:
    service = ProfileService(session, TelegramProfileProvider(callback.bot))
    target = callback_data.target_id or ctx.user.telegram_id
    report = await service.analyze(
        target,
        known_user=callback.from_user if target == ctx.user.telegram_id else None,
        requested_by_user_id=ctx.user.id,
    )
    await show(
        callback,
        rating_breakdown(report.rating, tr),
        _result_keyboard(tr, target_id=target),
    )


@router.message(F.forward_origin)
@router.message(F.forward_from)
async def analyze_forwarded(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
) -> None:
    """Разбор автора пересланного сообщения.

    Если человек закрыл ссылку на аккаунт в настройках приватности,
    Telegram не передаёт его id — и это нормальная работа приватности.
    """
    if await state.get_state() is not None:
        return  # идёт другой сценарий (например, подключение канала)

    origin = getattr(message, "forward_origin", None)
    origin_chat = getattr(origin, "chat", None) or message.forward_from_chat
    if origin_chat is not None and origin_chat.type == "channel":
        await message.answer(tr("profile.forwarded_from_channel"))
        return

    sender = getattr(origin, "sender_user", None) or message.forward_from
    if sender is None:
        await message.answer(
            tr("profile.forwarded_hidden"), reply_markup=_hidden_keyboard(tr)
        )
        return

    service = ProfileService(session, TelegramProfileProvider(message.bot))
    report = await service.analyze(
        sender.id, known_user=sender, requested_by_user_id=ctx.user.id
    )
    await message.answer(
        profile_card(report, tr), reply_markup=_result_keyboard(tr, target_id=sender.id)
    )


def _intro_keyboard(tr: Translator):
    builder = InlineKeyboardBuilder()
    builder.button(
        text=tr("profile.analyze_me"), callback_data=ProfileCB(action="me").pack()
    )
    builder.button(text=tr("common.why"), callback_data=NoteCB(code="3rd").pack())
    builder.button(
        text=tr("common.back_to_menu"), callback_data=MenuCB(section="main").pack()
    )
    builder.adjust(1)
    return builder.as_markup()


def _result_keyboard(tr: Translator, *, target_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(
        text=tr("rating.explain"),
        callback_data=ProfileCB(action="breakdown", target_id=target_id).pack(),
    )
    builder.button(text=tr("common.why"), callback_data=NoteCB(code="gft").pack())
    builder.button(
        text=tr("common.back"), callback_data=ProfileCB(action="intro").pack()
    )
    builder.adjust(1)
    return builder.as_markup()


def _hidden_keyboard(tr: Translator):
    builder = InlineKeyboardBuilder()
    builder.button(text=tr("common.why"), callback_data=NoteCB(code="3rd").pack())
    builder.button(
        text=tr("common.back_to_menu"), callback_data=MenuCB(section="main").pack()
    )
    builder.adjust(1)
    return builder.as_markup()

