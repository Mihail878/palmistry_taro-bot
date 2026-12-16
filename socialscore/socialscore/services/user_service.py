"""Пользователи и их тарифный контекст."""

from __future__ import annotations

from dataclasses import dataclass

from aiogram.types import User as TgUser
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.config import Settings
from socialscore.db.models import Plan, Subscription, User
from socialscore.db.repositories import (
    AccountRepository,
    SubscriptionRepository,
    UserRepository,
)
from socialscore.payments.plans import PlanLimits, limits_for


@dataclass(frozen=True, slots=True)
class UserContext:
    """Всё, что хендлеру нужно знать о пользователе."""

    user: User
    plan: Plan
    limits: PlanLimits
    channels_count: int
    subscription: Subscription | None = None

    @property
    def is_pro(self) -> bool:
        return self.plan is Plan.PRO

    @property
    def locale(self) -> str:
        return self.user.locale


class UserService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self.users = UserRepository(session)
        self.subscriptions = SubscriptionRepository(session)
        self.accounts = AccountRepository(session)

    async def register(self, tg_user: TgUser) -> tuple[User, bool]:
        locale = self._settings.default_locale
        if tg_user.language_code and tg_user.language_code.lower().startswith("en"):
            locale = "en"
        return await self.users.get_or_create(
            tg_user.id,
            username=tg_user.username,
            first_name=tg_user.first_name,
            last_name=tg_user.last_name,
            is_premium=tg_user.is_premium,
            default_locale=locale,
        )

    async def context(self, user: User) -> UserContext:
        subscription = await self.subscriptions.active_for_user(user.id)
        plan = subscription.plan if subscription else Plan.FREE
        return UserContext(
            user=user,
            plan=plan,
            limits=limits_for(plan, self._settings),
            channels_count=await self.accounts.count_for_user(user.id),
            subscription=subscription,
        )

    async def context_for(self, tg_user: TgUser) -> UserContext:
        user, _ = await self.register(tg_user)
        return await self.context(user)

    async def delete_everything(self, user: User) -> None:
        """Полное удаление данных пользователя (каскадом по внешним ключам)."""
        await self._session.delete(user)
        await self._session.flush()
