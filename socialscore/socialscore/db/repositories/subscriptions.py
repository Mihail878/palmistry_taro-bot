from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.db.base import utcnow
from socialscore.db.models import Plan, Subscription, SubscriptionStatus


class SubscriptionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def active_for_user(self, user_id: int) -> Subscription | None:
        """Активная не истёкшая подписка; истёкшие помечает expired."""
        subscription = await self.session.scalar(
            sa.select(Subscription)
            .where(
                Subscription.user_id == user_id,
                Subscription.status == SubscriptionStatus.ACTIVE,
            )
            .order_by(Subscription.expires_at.desc().nullslast())
            .limit(1)
        )
        if subscription is None:
            return None
        if subscription.expires_at is not None and subscription.expires_at <= utcnow():
            subscription.status = SubscriptionStatus.EXPIRED
            await self.session.flush()
            return None
        return subscription

    async def current_plan(self, user_id: int) -> Plan:
        subscription = await self.active_for_user(user_id)
        return subscription.plan if subscription else Plan.FREE

    async def grant(
        self,
        user_id: int,
        *,
        plan: Plan,
        expires_at: datetime | None,
        provider: str | None = None,
        external_payment_id: str | None = None,
        amount: int | None = None,
        currency: str | None = None,
        payload: dict | None = None,
    ) -> Subscription:
        subscription = Subscription(
            user_id=user_id,
            plan=plan,
            status=SubscriptionStatus.ACTIVE,
            starts_at=utcnow(),
            expires_at=expires_at,
            provider=provider,
            external_payment_id=external_payment_id,
            amount=amount,
            currency=currency,
            payload=payload,
        )
        self.session.add(subscription)
        await self.session.flush()
        return subscription

    async def cancel(self, subscription: Subscription) -> None:
        subscription.status = SubscriptionStatus.CANCELLED
        await self.session.flush()

    async def find_by_payment(self, external_payment_id: str) -> Subscription | None:
        return await self.session.scalar(
            sa.select(Subscription).where(
                Subscription.external_payment_id == external_payment_id
            )
        )
