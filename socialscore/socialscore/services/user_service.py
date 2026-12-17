"""Пользователи и их тарифный контекст."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import sqlalchemy as sa
from aiogram.types import User as TgUser
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.config import Settings
from socialscore.db.models import (
    ChannelSnapshot,
    ComparisonHistory,
    Notification,
    Plan,
    Post,
    Rating,
    RatingScope,
    Subscription,
    User,
)
from socialscore.db.repositories import (
    AccountRepository,
    NotificationRepository,
    SubscriptionRepository,
    UserRepository,
)
from socialscore.payments.plans import PlanLimits, limits_for


@dataclass(frozen=True, slots=True)
class UserDataSummary:
    """Что бот на самом деле хранит про этого человека.

    Карточка «Мои данные» раньше была текстом-обещанием. Числа честнее:
    человек видит не описание политики, а свои строки в базе.
    """

    channels: int
    snapshots: int
    posts: int
    ratings: int
    comparisons: int
    notifications: int
    since: datetime | None
    last_notification_at: datetime | None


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

    async def data_summary(self, user: User) -> UserDataSummary:
        """Счётчики строк этого пользователя — для карточки «Мои данные»."""
        accounts = await self.accounts.list_for_user(user.id)
        ids = [account.id for account in accounts]

        async def count(model: type, column, values: list[int] | None = None) -> int:
            if values is not None and not values:
                return 0
            where = column.in_(values) if values is not None else column == user.id
            return int(
                await self._session.scalar(
                    sa.select(sa.func.count()).select_from(model).where(where)
                )
                or 0
            )

        # Рейтинг канала привязан к аккаунту, рейтинг профиля — к telegram_id.
        ratings = int(
            await self._session.scalar(
                sa.select(sa.func.count())
                .select_from(Rating)
                .where(
                    sa.or_(
                        Rating.account_id.in_(ids) if ids else sa.false(),
                        sa.and_(
                            Rating.scope == RatingScope.PROFILE,
                            Rating.subject_id == user.telegram_id,
                        ),
                    )
                )
            )
            or 0
        )
        notifications = await NotificationRepository(self._session).recent_for_user(
            user.id, limit=1
        )
        return UserDataSummary(
            channels=len(accounts),
            snapshots=await count(ChannelSnapshot, ChannelSnapshot.account_id, ids),
            posts=await count(Post, Post.account_id, ids),
            ratings=ratings,
            comparisons=await count(ComparisonHistory, ComparisonHistory.user_id),
            notifications=await count(Notification, Notification.user_id),
            since=user.created_at,
            last_notification_at=notifications[0].created_at if notifications else None,
        )

    async def context_for(self, tg_user: TgUser) -> UserContext:
        user, _ = await self.register(tg_user)
        return await self.context(user)

    async def delete_everything(self, user: User) -> None:
        """Полное удаление данных пользователя (каскадом по внешним ключам)."""
        await self._session.delete(user)
        await self._session.flush()
