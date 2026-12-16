"""Раздел «Мой рейтинг»."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.bot.keyboards import MenuCB, ProfileCB, RatingCB
from socialscore.bot.keyboards.common import back_keyboard
from socialscore.bot.ui.cards import rating_breakdown
from socialscore.bot.ui.format import esc
from socialscore.bot.ui.render import send_chart, show
from socialscore.charts import render_rating_gauge
from socialscore.config import Settings
from socialscore.core.errors import ChannelAccessError
from socialscore.db.repositories import AccountRepository
from socialscore.integrations.telegram import TelegramChannelProvider
from socialscore.locales import Translator
from socialscore.services import ChannelService, UserContext

router = Router(name="rating")


@router.callback_query(MenuCB.filter(F.section == "rating"))
@router.callback_query(RatingCB.filter(F.action == "intro"))
async def intro(
    callback: CallbackQuery, session: AsyncSession, ctx: UserContext, tr: Translator
) -> None:
    accounts = await AccountRepository(session).list_for_user(ctx.user.id)
    builder = InlineKeyboardBuilder()
    builder.button(
        text=tr("rating.my_profile"), callback_data=ProfileCB(action="me").pack()
    )
    for account in accounts:
        builder.button(
            text=f"📊 {account.public_name}",
            callback_data=RatingCB(action="channel", account_id=account.id).pack(),
        )
    builder.button(
        text=tr("common.back_to_menu"), callback_data=MenuCB(section="main").pack()
    )
    builder.adjust(1)
    await show(callback, tr("rating.intro"), builder.as_markup())


@router.callback_query(RatingCB.filter(F.action == "channel"))
async def channel_rating(
    callback: CallbackQuery,
    callback_data: RatingCB,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
    settings: Settings,
) -> None:
    account = await AccountRepository(session).get_owned(
        callback_data.account_id, ctx.user.id
    )
    if account is None:
        await callback.answer(tr("common.not_found"), show_alert=True)
        return

    await callback.answer(tr("common.loading"))
    provider = TelegramChannelProvider(callback.bot)
    service = ChannelService(session, provider, settings)
    try:
        report = await service.build_report(account, ctx)
    except ChannelAccessError as exc:
        await show(
            callback,
            tr("channels.rights_lost", title=esc(account.public_name))
            + f"\n\n<i>{tr(exc.reason_key, status='—')}</i>",
            back_keyboard(tr, section="rating"),
        )
        return

    rating = report.rating
    subtitle = f"{rating.tier.emoji} {rating.tier.title}"
    png = await render_rating_gauge(
        rating.score,
        tier_key=rating.tier.key,
        title=account.public_name,
        subtitle=subtitle,
        max_possible=rating.max_possible,
    )
    builder = InlineKeyboardBuilder()
    builder.button(
        text=tr("rating.explain"),
        callback_data=RatingCB(action="explain", account_id=account.id).pack(),
    )
    builder.button(
        text=tr("common.back"), callback_data=RatingCB(action="intro").pack()
    )
    builder.adjust(1)
    await send_chart(
        callback,
        png,
        filename=f"rating_{account.id}.png",
        caption=rating_breakdown(rating, tr),
        markup=builder.as_markup(),
    )


@router.callback_query(RatingCB.filter(F.action == "explain"))
async def explain(
    callback: CallbackQuery,
    callback_data: RatingCB,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
    settings: Settings,
) -> None:
    account = await AccountRepository(session).get_owned(
        callback_data.account_id, ctx.user.id
    )
    if account is None:
        await show(callback, tr("rating.intro"), back_keyboard(tr, section="rating"))
        return

    service = ChannelService(session, TelegramChannelProvider(callback.bot), settings)
    report = await service.build_report(account, ctx)
    await show(
        callback,
        rating_breakdown(report.rating, tr),
        back_keyboard(tr, section="rating"),
    )
