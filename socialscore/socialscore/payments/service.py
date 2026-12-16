"""Платежи.

Архитектура готова, приём денег по умолчанию выключен
(``PAYMENTS_PROVIDER=disabled``). Пока он выключен, сервис честно
отказывается создавать счёт — вместо того чтобы показывать кнопку,
которая ничего не делает.

Включение:
  * ``telegram_stars`` — счёт в Telegram Stars (XTR), провайдер не нужен;
  * ``provider_token`` — счёт через платёжного провайдера @BotFather.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from socialscore.config import PaymentsProvider, Settings
from socialscore.db.base import utcnow
from socialscore.db.models import Plan
from socialscore.db.repositories import SubscriptionRepository

PRO_PERIOD_DAYS = 30


@dataclass(frozen=True, slots=True)
class PaymentIntent:
    """Готовый к отправке счёт."""

    title: str
    description: str
    payload: str
    currency: str
    amount: int
    provider_token: str


class PaymentService:
    def __init__(self, settings: Settings, subscriptions: SubscriptionRepository) -> None:
        self._settings = settings
        self._subscriptions = subscriptions

    @property
    def enabled(self) -> bool:
        return self._settings.payments_enabled

    def build_intent(self, user_id: int) -> PaymentIntent | None:
        """Счёт на PRO. None — если приём оплаты выключен."""
        if not self.enabled:
            return None
        provider = self._settings.payments_provider
        if provider is PaymentsProvider.TELEGRAM_STARS:
            return PaymentIntent(
                title="SocialScore PRO",
                description=f"PRO на {PRO_PERIOD_DAYS} дней",
                payload=f"pro:{user_id}:{int(utcnow().timestamp())}",
                currency="XTR",
                amount=self._settings.pro_price_stars,
                provider_token="",  # Stars не требуют токена провайдера
            )
        return PaymentIntent(
            title="SocialScore PRO",
            description=f"PRO на {PRO_PERIOD_DAYS} дней",
            payload=f"pro:{user_id}:{int(utcnow().timestamp())}",
            currency="RUB",
            amount=self._settings.pro_price_stars * 100,
            provider_token=self._settings.payments_provider_token.get_secret_value(),
        )

    async def activate_pro(
        self,
        user_id: int,
        *,
        external_payment_id: str,
        amount: int | None = None,
        currency: str | None = None,
        payload: dict | None = None,
    ) -> bool:
        """Включает PRO после подтверждённой оплаты.

        Идемпотентно: повторный апдейт по тому же платежу ничего не меняет.
        """
        existing = await self._subscriptions.find_by_payment(external_payment_id)
        if existing is not None:
            return False
        await self._subscriptions.grant(
            user_id,
            plan=Plan.PRO,
            expires_at=utcnow() + timedelta(days=PRO_PERIOD_DAYS),
            provider=str(self._settings.payments_provider),
            external_payment_id=external_payment_id,
            amount=amount,
            currency=currency,
            payload=payload,
        )
        return True
