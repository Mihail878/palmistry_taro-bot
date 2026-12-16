"""Раздел «История статистики»."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.analytics import compute_growth
from socialscore.analytics.series import build_daily_series
from socialscore.bot.keyboards import HistoryCB, MenuCB
from socialscore.bot.keyboards.callbacks import NoteCB
from socialscore.bot.keyboards.common import back_keyboard
from socialscore.bot.ui.format import (
    esc,
    fmt_date,
    fmt_percent,
    fmt_signed,
    mono_table,
)
from socialscore.bot.ui.render import send_chart, show
from socialscore.charts import render_subscribers_chart
from socialscore.config import Settings
from socialscore.db.models import Plan
from socialscore.db.repositories import AccountRepository, SnapshotRepository
from socialscore.locales import Translator
from socialscore.services import UserContext

router = Router(name="history")

PERIODS = (7, 30, 90)


@router.callback_query(MenuCB.filter(F.section == "history"))
@router.callback_query(HistoryCB.filter(F.action == "list"))
async def pick_channel(
    callback: CallbackQuery, session: AsyncSession, ctx: UserContext, tr: Translator
) -> None:
    accounts = await AccountRepository(session).list_for_user(ctx.user.id)
    if not accounts:
        await show(callback, tr("channels.empty"), back_keyboard(tr))
        return

    builder = InlineKeyboardBuilder()
    for account in accounts:
        builder.button(
            text=account.public_name,
            callback_data=HistoryCB(action="open", account_id=account.id).pack(),
        )
    builder.button(
        text=tr("common.back_to_menu"), callback_data=MenuCB(section="main").pack()
    )
    builder.adjust(1)
    await show(
        callback,
        f"{tr('history.title')}\n\n{tr('history.pick_channel')}",
        builder.as_markup(),
    )


@router.callback_query(HistoryCB.filter(F.action == "open"))
async def show_history(
    callback: CallbackQuery,
    callback_data: HistoryCB,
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

    snapshots_repo = SnapshotRepository(session)
    total = await snapshots_repo.count(account.id)
    if total == 0:
        await show(
            callback,
            tr("history.no_snapshots", interval=settings.snapshot_interval_minutes),
            back_keyboard(tr, section="history"),
        )
        return

    # Таблицей, а не списком: три периода читают колонкой, и в моноширинном
    # блоке цифры выстраиваются друг под другом. Разметка внутри <pre>
    # запрещена, поэтому значения здесь — чистый текст.
    locale = tr.locale
    table: list[list[str]] = []
    for period in PERIODS:
        label = tr(f"history.period_{period}")
        if period > ctx.limits.history_days:
            table.append([label, tr("history.locked_cell")])
            continue
        series = await snapshots_repo.series(account.id, days=period)
        growth = compute_growth(series, period_days=period)
        if not growth.absolute.is_present:
            table.append([label, tr("common.no_data")])
            continue
        value = fmt_signed(growth.absolute.value, locale)
        if growth.percent.is_present:
            value += (
                " "
                + fmt_percent(float(growth.percent.value), 2, locale, signed=True)
            )
        table.append([label, value])

    limit_note = ""
    if ctx.plan is Plan.FREE:
        limit_note = tr(
            "history.limited",
            plan=ctx.plan.value.upper(),
            days=ctx.limits.history_days,
            pro_days=settings.pro_history_days,
        )

    oldest = await snapshots_repo.series(account.id, days=3650)
    await show(
        callback,
        tr(
            "history.summary",
            title=esc(account.public_name),
            snapshots=f"<b>{total}</b> {tr.plural('plural.snapshots', total)}",
            since=fmt_date(
                oldest[0].taken_at if oldest else account.connected_at, locale=locale
            ),
            rows=mono_table(table, align="lr"),
            limit_note=limit_note,
        ),
        _history_keyboard(account.id, tr, limits_days=ctx.limits.history_days),
    )


@router.callback_query(HistoryCB.filter(F.action == "chart"))
async def history_chart(
    callback: CallbackQuery,
    callback_data: HistoryCB,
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

    days = min(callback_data.days, ctx.limits.history_days)
    snapshots = await SnapshotRepository(session).series(account.id, days=days)
    points = build_daily_series(snapshots)
    if len(points) < 2:
        await show(
            callback,
            tr(
                "channels.not_enough_for_chart",
                points=len(points),
                interval=settings.snapshot_interval_minutes,
            ),
            back_keyboard(tr, section="history"),
        )
        return

    png = await render_subscribers_chart(
        points,
        title=account.public_name,
        period_label=tr(f"history.period_{callback_data.days}"),
        y_label=tr("cap.subscribers"),
    )
    await send_chart(
        callback,
        png,
        filename=f"history_{account.id}_{days}.png",
        caption=f"📈 {esc(account.public_name)}",
        markup=_history_keyboard(account.id, tr, limits_days=ctx.limits.history_days),
    )


def _history_keyboard(account_id: int, tr: Translator, *, limits_days: int):
    builder = InlineKeyboardBuilder()
    for period in PERIODS:
        if period > limits_days:
            continue
        builder.button(
            text=f"📈 {tr(f'history.period_{period}')}",
            callback_data=HistoryCB(
                action="chart", account_id=account_id, days=period
            ).pack(),
        )
    builder.button(text=tr("common.why"), callback_data=NoteCB(code="grw").pack())
    builder.button(
        text=tr("common.back"), callback_data=HistoryCB(action="list").pack()
    )
    builder.adjust(3, 1, 1)
    return builder.as_markup()
