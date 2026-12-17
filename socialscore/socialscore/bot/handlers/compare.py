"""Раздел «Сравнение каналов»."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.bot.keyboards import CompareCB, MenuCB
from socialscore.bot.keyboards.common import back_keyboard
from socialscore.bot.ui.cards import comparison_card, comparison_log_card
from socialscore.bot.ui.format import truncate
from socialscore.bot.ui.render import send_chart, show
from socialscore.charts import render_comparison_chart
from socialscore.config import Settings
from socialscore.core.errors import ChannelAccessError
from socialscore.db.repositories import AccountRepository, ComparisonRepository
from socialscore.integrations.telegram import TelegramChannelProvider
from socialscore.locales import Translator
from socialscore.services import ChannelService, ComparisonService, UserContext

router = Router(name="compare")


@router.callback_query(MenuCB.filter(F.section == "compare"))
@router.callback_query(CompareCB.filter(F.action == "start"))
async def start(
    callback: CallbackQuery, session: AsyncSession, ctx: UserContext, tr: Translator
) -> None:
    if not ctx.limits.comparison:
        await show(callback, tr("compare.pro_only"), back_keyboard(tr))
        return

    accounts = await AccountRepository(session).list_for_user(ctx.user.id)
    if len(accounts) < 2:
        await show(
            callback,
            tr("compare.need_two", count=len(accounts)),
            back_keyboard(tr),
        )
        return

    builder = InlineKeyboardBuilder()
    for account in accounts:
        builder.button(
            text=account.public_name,
            callback_data=CompareCB(action="right", left_id=account.id).pack(),
        )
    builder.button(
        text=tr("compare.log"), callback_data=CompareCB(action="log").pack()
    )
    builder.button(
        text=tr("common.back_to_menu"), callback_data=MenuCB(section="main").pack()
    )
    builder.adjust(1)
    text = f"{tr('compare.title')}\n\n{tr('compare.pick_first')}"
    await show(callback, text, builder.as_markup())


@router.callback_query(CompareCB.filter(F.action == "log"))
async def show_log(
    callback: CallbackQuery, session: AsyncSession, ctx: UserContext, tr: Translator
) -> None:
    """Прошлые сравнения с возможностью повторить любое."""
    if not ctx.limits.comparison:
        await show(callback, tr("compare.pro_only"), back_keyboard(tr))
        return

    entries = await ComparisonRepository(session).recent(ctx.user.id, limit=10)
    accounts = await AccountRepository(session).list_for_user(ctx.user.id)
    alive = {account.id: account.public_name for account in accounts}

    builder = InlineKeyboardBuilder()
    gone = False
    for entry in entries[:5]:
        both_alive = entry.left_account_id in alive and entry.right_account_id in alive
        if not both_alive:
            gone = True
            continue
        builder.button(
            text=tr(
                "compare.repeat",
                left=truncate(entry.left_label, 12),
                right=truncate(entry.right_label, 12),
            ),
            callback_data=CompareCB(
                action="run",
                left_id=entry.left_account_id,
                right_id=entry.right_account_id,
            ).pack(),
        )
    builder.button(
        text=tr("common.back"), callback_data=CompareCB(action="start").pack()
    )
    builder.adjust(1)

    text = comparison_log_card(entries, tr, name_of=alive)
    if gone:
        text = f"{text}\n{tr('compare.log_gone')}"
    await show(callback, text, builder.as_markup())


@router.callback_query(CompareCB.filter(F.action == "right"))
async def pick_second(
    callback: CallbackQuery,
    callback_data: CompareCB,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
) -> None:
    accounts = await AccountRepository(session).list_for_user(ctx.user.id)
    builder = InlineKeyboardBuilder()
    for account in accounts:
        if account.id == callback_data.left_id:
            continue
        builder.button(
            text=account.public_name,
            callback_data=CompareCB(
                action="run", left_id=callback_data.left_id, right_id=account.id
            ).pack(),
        )
    builder.button(
        text=tr("common.back"), callback_data=CompareCB(action="start").pack()
    )
    builder.adjust(1)
    await show(
        callback, f"{tr('compare.title')}\n\n{tr('compare.pick_second')}", builder.as_markup()
    )


@router.callback_query(CompareCB.filter(F.action == "run"))
async def run(
    callback: CallbackQuery,
    callback_data: CompareCB,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
    settings: Settings,
) -> None:
    if callback_data.left_id == callback_data.right_id:
        await callback.answer(tr("compare.same_channel"), show_alert=True)
        return

    accounts = AccountRepository(session)
    left_account = await accounts.get_owned(callback_data.left_id, ctx.user.id)
    right_account = await accounts.get_owned(callback_data.right_id, ctx.user.id)
    if left_account is None or right_account is None:
        await callback.answer(tr("common.not_found"), show_alert=True)
        return

    await callback.answer(tr("common.loading"))
    service = ChannelService(session, TelegramChannelProvider(callback.bot), settings)
    try:
        left = await service.build_report(left_account, ctx)
        right = await service.build_report(right_account, ctx)
    except ChannelAccessError as exc:
        await show(
            callback, tr(exc.reason_key, status="—"), back_keyboard(tr)
        )
        return

    comparison = ComparisonService(session)
    rows = comparison.build_rows(left, right)
    winner = comparison.verdict(rows)
    await comparison.save(user_id=ctx.user.id, left=left, right=right, rows=rows)

    text = comparison_card(
        rows,
        left_name=left_account.public_name,
        right_name=right_account.public_name,
        winner=winner,
        tr=tr,
    )

    after = InlineKeyboardBuilder()
    after.button(text=tr("compare.log"), callback_data=CompareCB(action="log").pack())
    after.button(
        text=tr("common.back_to_menu"), callback_data=MenuCB(section="main").pack()
    )
    after.adjust(1)
    markup = after.as_markup()

    chartable = [row for row in rows if row.left is not None and row.right is not None]
    if chartable:
        # Метрики несопоставимы по масштабу (подписчики против процентов),
        # поэтому на графике — доля от лидера по каждой строке.
        # Абсолютные значения остаются в текстовой карточке.
        left_values, right_values = [], []
        for row in chartable:
            peak = max(abs(row.left), abs(row.right)) or 1.0
            left_values.append(row.left / peak * 100.0)
            right_values.append(row.right / peak * 100.0)
        png = await render_comparison_chart(
            [tr(f"cap.{row.key}") for row in chartable],
            left_values,
            right_values,
            left_name=left_account.public_name,
            right_name=right_account.public_name,
            title=tr("compare.chart_title"),
        )
        await send_chart(
            callback,
            png,
            filename="comparison.png",
            caption=text,
            markup=markup,
        )
        return

    await show(callback, text, markup)
