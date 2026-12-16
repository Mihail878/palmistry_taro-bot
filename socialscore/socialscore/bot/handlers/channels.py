"""Раздел «Аналитика канала»."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.analytics.series import build_daily_series
from socialscore.bot.keyboards import (
    ChannelCB,
    MenuCB,
    channel_actions_keyboard,
    channel_list_keyboard,
    channels_empty_keyboard,
)
from socialscore.bot.keyboards.common import back_keyboard, confirm_keyboard
from socialscore.bot.states import ChannelStates
from socialscore.bot.ui.cards import channel_card, top_posts_card
from socialscore.bot.ui.format import esc, fmt_int
from socialscore.bot.ui.render import send_chart, send_document, show
from socialscore.charts import render_posting_activity_chart, render_subscribers_chart
from socialscore.config import Settings
from socialscore.core.errors import (
    ChannelAccessError,
    ChannelAlreadyConnected,
    PlanLimitReached,
)
from socialscore.db.models import ConnectedAccount
from socialscore.db.repositories import PostRepository, SnapshotRepository
from socialscore.exporters import build_channel_csv
from socialscore.integrations.telegram import TelegramChannelProvider
from socialscore.locales import Translator
from socialscore.services import ChannelService, UserContext

router = Router(name="channels")


def _service(
    session: AsyncSession, provider: TelegramChannelProvider, settings: Settings
) -> ChannelService:
    return ChannelService(session, provider, settings)


# ── список ─────────────────────────────────────────────────────────
@router.callback_query(MenuCB.filter(F.section == "channels"))
@router.callback_query(ChannelCB.filter(F.action == "list"))
async def channel_list(
    callback: CallbackQuery, session: AsyncSession, ctx: UserContext, tr: Translator
) -> None:
    accounts = await _accounts(session, ctx)
    if not accounts:
        await show(callback, tr("channels.empty"), channels_empty_keyboard(tr))
        return

    lines = [tr("channels.list")]
    for account in accounts:
        warn = "" if account.bot_is_admin else " ⚠️"
        lines.append(f"• <b>{esc(account.public_name)}</b>{warn}")
    await show(
        callback,
        "\n".join(lines),
        channel_list_keyboard(
            accounts, tr, can_add=len(accounts) < ctx.limits.max_channels
        ),
    )


# ── подключение ────────────────────────────────────────────────────
@router.callback_query(ChannelCB.filter(F.action == "add"))
async def ask_channel(
    callback: CallbackQuery,
    state: FSMContext,
    ctx: UserContext,
    tr: Translator,
) -> None:
    if ctx.channels_count >= ctx.limits.max_channels:
        await show(
            callback,
            tr(
                "channels.limit",
                plan=ctx.plan.value.upper(),
                limit=ctx.limits.max_channels,
            ),
            back_keyboard(tr, section="channels"),
        )
        return

    bot_user = await callback.bot.get_me()
    await state.set_state(ChannelStates.waiting_for_channel)
    await show(
        callback,
        tr("channels.add_prompt", bot=f"@{bot_user.username}"),
        back_keyboard(tr, section="channels"),
    )


@router.message(ChannelStates.waiting_for_channel)
async def receive_channel(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
    settings: Settings,
) -> None:
    """Принимает @username, ссылку t.me или пересланный пост канала."""
    raw = _extract_channel_reference(message)
    if raw is None:
        await message.answer(tr("error.chat_not_found"))
        return

    status = await message.answer(tr("channels.checking"))
    provider = TelegramChannelProvider(message.bot)
    service = _service(session, provider, settings)

    try:
        account = await service.connect(ctx, raw)
    except PlanLimitReached as exc:
        await status.edit_text(
            tr("channels.limit", plan=ctx.plan.value.upper(), limit=exc.limit)
        )
        await state.clear()
        return
    except ChannelAlreadyConnected:
        await status.edit_text(tr("channels.already"))
        await state.clear()
        return
    except ChannelAccessError as exc:
        await status.edit_text(tr(exc.reason_key, status=exc.detail or "—"))
        return  # состояние не сбрасываем: пусть пришлёт другой канал

    await state.clear()
    subscribers = await provider.fetch_subscribers(account.external_id)
    await status.edit_text(
        tr(
            "channels.connected",
            title=esc(account.public_name),
            subscribers=(
                f"<b>{fmt_int(subscribers, tr.locale)}</b> "
                f"{tr.plural('plural.subscribers', int(subscribers or 0))}"
                if subscribers is not None
                else tr("common.no_data")
            ),
            interval=settings.snapshot_interval_minutes,
        ),
        reply_markup=_open_keyboard(account.id, tr),
    )


def _extract_channel_reference(message: Message) -> str | None:
    """Достаёт ссылку на канал из текста или из пересланного поста."""
    origin = getattr(message, "forward_origin", None)
    origin_chat = getattr(origin, "chat", None)
    if origin_chat is not None and origin_chat.type == "channel":
        return str(origin_chat.id)
    if message.forward_from_chat is not None:
        return str(message.forward_from_chat.id)
    if message.text:
        return message.text.strip()
    return None


# ── карточка канала ────────────────────────────────────────────────
@router.callback_query(ChannelCB.filter(F.action == "open"))
async def open_channel(
    callback: CallbackQuery,
    callback_data: ChannelCB,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
    settings: Settings,
) -> None:
    account = await _owned(session, ctx, callback_data.account_id)
    if account is None:
        await callback.answer(tr("common.not_found"), show_alert=True)
        return

    provider = TelegramChannelProvider(callback.bot)
    service = _service(session, provider, settings)

    try:
        report = await service.build_report(account, ctx)
    except ChannelAccessError as exc:
        await service.verify_rights(account)
        await show(
            callback,
            tr("channels.rights_lost", title=esc(account.public_name))
            + f"\n\n<i>{tr(exc.reason_key, status='—')}</i>",
            back_keyboard(tr, section="channels"),
        )
        return

    await show(
        callback,
        channel_card(report, tr, interval_minutes=settings.snapshot_interval_minutes),
        channel_actions_keyboard(
            account.id,
            tr,
            show_activity_chart=ctx.limits.activity_charts,
            show_export=ctx.limits.export,
        ),
    )


# ── графики ────────────────────────────────────────────────────────
@router.callback_query(ChannelCB.filter(F.action == "subs"))
async def subscribers_chart(
    callback: CallbackQuery,
    callback_data: ChannelCB,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
    settings: Settings,
) -> None:
    account = await _owned(session, ctx, callback_data.account_id)
    if account is None:
        await callback.answer(tr("common.not_found"), show_alert=True)
        return

    days = min(30, ctx.limits.history_days)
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
            back_keyboard(tr, section="channels"),
        )
        return

    png = await render_subscribers_chart(
        points,
        title=account.public_name,
        period_label=tr(f"history.period_{days}" if days in (7, 30, 90) else "history.period_30"),
        y_label=tr("cap.subscribers"),
    )
    await send_chart(
        callback,
        png,
        filename=f"subscribers_{account.id}.png",
        caption=f"📈 {esc(account.public_name)}",
        markup=_open_keyboard(account.id, tr),
    )


@router.callback_query(ChannelCB.filter(F.action == "acts"))
async def activity_chart(
    callback: CallbackQuery,
    callback_data: ChannelCB,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
) -> None:
    if not ctx.limits.activity_charts:
        await callback.answer(tr("pro.feature_locked"), show_alert=True)
        return

    account = await _owned(session, ctx, callback_data.account_id)
    if account is None:
        await callback.answer(tr("common.not_found"), show_alert=True)
        return

    daily = await PostRepository(session).daily_counts(account.id, days=30)
    if not daily:
        await show(
            callback, tr("channels.no_posts_yet"), back_keyboard(tr, section="channels")
        )
        return

    png = await render_posting_activity_chart(
        daily,
        title=account.public_name,
        period_label=tr("history.period_30"),
        y_label=tr("cap.posts"),
    )
    await send_chart(
        callback,
        png,
        filename=f"activity_{account.id}.png",
        caption=f"📊 {esc(account.public_name)}",
        markup=_open_keyboard(account.id, tr),
    )


@router.callback_query(ChannelCB.filter(F.action == "csv"))
async def export_csv(
    callback: CallbackQuery,
    callback_data: ChannelCB,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
    settings: Settings,
) -> None:
    """Выгрузка посуточной статистики канала в CSV."""
    if not ctx.limits.export:
        await callback.answer(tr("pro.feature_locked"), show_alert=True)
        return

    account = await _owned(session, ctx, callback_data.account_id)
    if account is None:
        await callback.answer(tr("common.not_found"), show_alert=True)
        return

    service = ChannelService(session, TelegramChannelProvider(callback.bot), settings)
    report = await service.build_csv_report(account, days=ctx.limits.history_days)
    if not report.rows:
        await show(
            callback,
            tr("channels.export_empty", interval=settings.snapshot_interval_minutes),
            _open_keyboard(account.id, tr),
        )
        return

    payload = build_channel_csv(
        report,
        [
            tr("export.col_date"),
            tr("export.col_subscribers"),
            tr("export.col_change"),
            tr("export.col_posts"),
            tr("export.col_reactions"),
        ],
    )
    await send_document(
        callback,
        payload,
        filename=report.filename,
        caption=tr(
            "channels.export_caption",
            title=esc(account.public_name),
            days=ctx.limits.history_days,
            rows=len(report.rows),
        ),
        markup=_open_keyboard(account.id, tr),
    )


@router.callback_query(ChannelCB.filter(F.action == "top"))
async def top_posts(
    callback: CallbackQuery,
    callback_data: ChannelCB,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
    settings: Settings,
) -> None:
    account = await _owned(session, ctx, callback_data.account_id)
    if account is None:
        await callback.answer(tr("common.not_found"), show_alert=True)
        return

    provider = TelegramChannelProvider(callback.bot)
    report = await _service(session, provider, settings).build_report(account, ctx)
    await show(callback, top_posts_card(report, tr), _open_keyboard(account.id, tr))


# ── отключение ─────────────────────────────────────────────────────
@router.callback_query(ChannelCB.filter(F.action == "rm"))
async def confirm_remove(
    callback: CallbackQuery,
    callback_data: ChannelCB,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
) -> None:
    account = await _owned(session, ctx, callback_data.account_id)
    if account is None:
        await callback.answer(tr("common.not_found"), show_alert=True)
        return
    await show(
        callback,
        tr("channels.confirm_remove", title=esc(account.public_name)),
        confirm_keyboard(
            tr,
            confirm_callback=ChannelCB(action="rmok", account_id=account.id).pack(),
            cancel_callback=ChannelCB(action="open", account_id=account.id).pack(),
            confirm_text=tr("channels.remove"),
        ),
    )


@router.callback_query(ChannelCB.filter(F.action == "rmok"))
async def do_remove(
    callback: CallbackQuery,
    callback_data: ChannelCB,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
    settings: Settings,
) -> None:
    account = await _owned(session, ctx, callback_data.account_id)
    if account is None:
        await callback.answer(tr("common.not_found"), show_alert=True)
        return
    provider = TelegramChannelProvider(callback.bot)
    await _service(session, provider, settings).disconnect(account)
    await callback.answer(tr("channels.removed"))
    await channel_list(callback, session, ctx, tr)


# ── вспомогательное ────────────────────────────────────────────────
async def _accounts(
    session: AsyncSession, ctx: UserContext
) -> list[ConnectedAccount]:
    from socialscore.db.repositories import AccountRepository

    return await AccountRepository(session).list_for_user(ctx.user.id)


async def _owned(
    session: AsyncSession, ctx: UserContext, account_id: int
) -> ConnectedAccount | None:
    from socialscore.db.repositories import AccountRepository

    return await AccountRepository(session).get_owned(account_id, ctx.user.id)


def _open_keyboard(account_id: int, tr: Translator):
    builder = InlineKeyboardBuilder()
    builder.button(
        text=tr("menu.channels"),
        callback_data=ChannelCB(action="open", account_id=account_id).pack(),
    )
    builder.button(
        text=tr("common.back_to_menu"), callback_data=MenuCB(section="main").pack()
    )
    builder.adjust(1)
    return builder.as_markup()
