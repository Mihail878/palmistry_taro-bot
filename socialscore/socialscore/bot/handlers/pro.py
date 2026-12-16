"""Раздел PRO и платежи.

Пока ``PAYMENTS_PROVIDER=disabled``, кнопка оплаты показывает честное
объяснение, а не неработающий счёт.
"""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, LabeledPrice, Message, PreCheckoutQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.bot.keyboards import MenuCB, ProCB
from socialscore.bot.keyboards.common import back_keyboard
from socialscore.bot.ui.format import fmt_date
from socialscore.bot.ui.render import show
from socialscore.config import Settings
from socialscore.core.logging import get_logger
from socialscore.db.models import Plan
from socialscore.db.repositories import SubscriptionRepository
from socialscore.locales import Translator
from socialscore.payments import PaymentService
from socialscore.services import UserContext

router = Router(name="pro")
logger = get_logger(__name__)


@router.callback_query(MenuCB.filter(F.section == "pro"))
@router.callback_query(ProCB.filter(F.action == "card"))
async def pro_card(
    callback: CallbackQuery, ctx: UserContext, tr: Translator, settings: Settings
) -> None:
    expires_line = (
        tr("pro.expires", date=fmt_date(ctx.subscription.expires_at))
        if ctx.subscription and ctx.subscription.expires_at
        else tr("pro.no_expiry")
    )
    text = tr(
        "pro.card",
        plan=ctx.plan.value.upper(),
        expires_line=expires_line,
        free_days=settings.free_history_days,
        pro_channels=settings.pro_max_channels,
        pro_days=settings.pro_history_days,
    )

    builder = InlineKeyboardBuilder()
    if ctx.plan is Plan.FREE:
        builder.button(text=tr("pro.buy"), callback_data=ProCB(action="buy").pack())
    builder.button(
        text=tr("common.back_to_menu"), callback_data=MenuCB(section="main").pack()
    )
    builder.adjust(1)
    await show(callback, text, builder.as_markup())


@router.callback_query(ProCB.filter(F.action == "buy"))
async def buy(
    callback: CallbackQuery,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
    settings: Settings,
) -> None:
    if ctx.plan is Plan.PRO:
        await callback.answer(tr("pro.already"), show_alert=True)
        return

    service = PaymentService(settings, SubscriptionRepository(session))
    intent = service.build_intent(ctx.user.telegram_id)
    if intent is None:
        await show(callback, tr("pro.payments_disabled"), back_keyboard(tr, section="pro"))
        return

    await callback.message.answer_invoice(
        title=intent.title,
        description=intent.description,
        payload=intent.payload,
        provider_token=intent.provider_token,
        currency=intent.currency,
        prices=[LabeledPrice(label=intent.title, amount=intent.amount)],
    )
    await callback.answer()


@router.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery) -> None:
    """Подтверждаем счёт: товар цифровой, склада нет — отказывать не за что."""
    await query.answer(ok=True)


@router.message(F.successful_payment)
async def payment_done(
    message: Message,
    session: AsyncSession,
    ctx: UserContext,
    tr: Translator,
    settings: Settings,
) -> None:
    payment = message.successful_payment
    subscriptions = SubscriptionRepository(session)
    service = PaymentService(settings, subscriptions)
    activated = await service.activate_pro(
        ctx.user.id,
        external_payment_id=payment.telegram_payment_charge_id,
        amount=payment.total_amount,
        currency=payment.currency,
        payload={"invoice_payload": payment.invoice_payload},
    )
    logger.info(
        "payment_processed",
        user_id=ctx.user.id,
        charge_id=payment.telegram_payment_charge_id,
        activated=activated,
    )
    if not activated:
        # Повторная доставка того же платежа — подписку не дублируем.
        await message.answer(tr("pro.already"))
        return
    subscription = await subscriptions.active_for_user(ctx.user.id)
    await message.answer(
        tr("pro.activated", date=fmt_date(subscription.expires_at if subscription else None))
    )
