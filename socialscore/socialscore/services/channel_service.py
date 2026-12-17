"""Подключение каналов и сбор отчёта по ним."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.analytics import (
    EngagementStats,
    GrowthStats,
    compute_engagement,
    compute_growth,
)
from socialscore.analytics.series import build_daily_series
from socialscore.config import Settings
from socialscore.core.errors import (
    ChannelAccessError,
    ChannelAlreadyConnected,
    PlanLimitReached,
)
from socialscore.core.logging import get_logger
from socialscore.db.base import utcnow
from socialscore.db.models import ConnectedAccount, Platform, Post, RatingScope
from socialscore.db.models.account import AccountKind
from socialscore.db.repositories import (
    AccountRepository,
    PostRepository,
    RatingRepository,
    SnapshotRepository,
)
from socialscore.exporters.csv_report import ChannelCsvReport, ChannelCsvRow
from socialscore.integrations.base import ChannelProfile
from socialscore.integrations.telegram import TelegramChannelProvider
from socialscore.ratings.channel import ChannelRatingInput, score_channel
from socialscore.ratings.engine import RatingResult
from socialscore.services.user_service import UserContext

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ChannelReport:
    """Готовый отчёт по каналу — хендлер только форматирует его."""

    account: ConnectedAccount
    profile: ChannelProfile
    growth_7d: GrowthStats
    growth_30d: GrowthStats
    engagement: EngagementStats
    rating: RatingResult
    posts_total: int
    posts_30d: int
    snapshots_count: int
    observed_since: datetime | None
    top_posts: list[Post]
    latest_posts: list[Post]
    """Последние посты. Нужны, когда реакций ещё нет: иначе экран
    «Лучшие посты» был бы пустым и человек решил бы, что бот не работает."""


class ChannelService:
    def __init__(
        self,
        session: AsyncSession,
        provider: TelegramChannelProvider,
        settings: Settings,
    ) -> None:
        self._session = session
        self._provider = provider
        self._settings = settings
        self.accounts = AccountRepository(session)
        self.snapshots = SnapshotRepository(session)
        self.posts = PostRepository(session)
        self.ratings = RatingRepository(session)

    # ── подключение ──────────────────────────────────────────────────
    async def connect(self, context: UserContext, raw: str) -> ConnectedAccount:
        """Подключает канал по @username, ссылке t.me или chat_id.

        Порядок важен: сначала проверяем права бота, и только потом
        создаём запись. Иначе в базе появился бы канал, из которого
        статистика всё равно не придёт.
        """
        if context.channels_count >= context.limits.max_channels:
            raise PlanLimitReached(context.limits.max_channels)

        external_id = self._provider.normalize_input(raw)
        profile = await self._provider.fetch_profile(external_id)
        admin = await self._provider.check_admin(profile.external_id)
        if not admin.is_admin:
            raise ChannelAccessError("error.not_admin", detail=admin.status)

        existing = await self.accounts.find_by_external(
            context.user.id, profile.external_id
        )
        if existing is not None and existing.is_active:
            raise ChannelAlreadyConnected(profile.external_id)

        account = existing or ConnectedAccount(
            user_id=context.user.id,
            platform=Platform.TELEGRAM,
            kind=AccountKind.CHANNEL,
            external_id=profile.external_id,
        )
        account.is_active = True
        account.username = profile.username
        account.title = profile.title
        account.description = profile.description
        account.invite_link = profile.invite_link
        account.linked_chat_id = profile.linked_chat_id
        account.bot_is_admin = True
        account.bot_rights = dict(admin.rights)
        account.connected_at = account.connected_at or utcnow()
        account.last_checked_at = utcnow()
        account.last_error = None
        if existing is None:
            self.accounts.add(account)
        await self._session.flush()

        # Первый срез — точка отсчёта всей динамики.
        await self.snapshots.add(account.id, subscribers=profile.subscribers)
        logger.info(
            "channel_connected",
            account_id=account.id,
            chat_id=profile.external_id,
            subscribers=profile.subscribers,
        )
        return account

    async def connect_from_chat_id(
        self, context: UserContext, chat_id: int
    ) -> ConnectedAccount:
        return await self.connect(context, str(chat_id))

    async def disconnect(self, account: ConnectedAccount) -> None:
        """Отключает канал, оставляя историю: данные пользователя не теряются."""
        await self.accounts.deactivate(account)
        logger.info("channel_disconnected", account_id=account.id)

    # ── выгрузка ─────────────────────────────────────────────────────
    async def build_csv_report(
        self, account: ConnectedAccount, *, days: int
    ) -> ChannelCsvReport:
        """Посуточная таблица для CSV.

        Строки — только те дни, по которым есть хоть что-то: срез,
        публикация или реакция. Дни без данных не придумываются,
        иначе в файле появились бы нули, которых никто не измерял.
        """
        snapshots = await self.snapshots.series(account.id, days=days)
        subscribers = {
            point.day: point.value for point in build_daily_series(snapshots)
        }
        posts = dict(await self.posts.daily_counts(account.id, days=days))
        reactions = dict(await self.posts.daily_reactions(account.id, days=days))

        rows: list[ChannelCsvRow] = []
        previous: int | None = None
        for day in sorted(set(subscribers) | set(posts) | set(reactions)):
            value = subscribers.get(day)
            change = None if value is None or previous is None else value - previous
            rows.append(
                ChannelCsvRow(
                    day=day,
                    subscribers=value,
                    daily_change=change,
                    posts=posts.get(day, 0),
                    reactions=reactions.get(day, 0),
                )
            )
            if value is not None:
                previous = value

        return ChannelCsvReport(
            title=account.public_name,
            username=account.username,
            rows=rows,
        )

    # ── отчёт ────────────────────────────────────────────────────────
    async def build_report(
        self, account: ConnectedAccount, context: UserContext
    ) -> ChannelReport:
        profile = await self._provider.fetch_profile(account.external_id)
        await self._refresh_account(account, profile)

        history_days = context.limits.history_days
        snapshots_30 = await self.snapshots.series(
            account.id, days=min(30, history_days)
        )
        week_ago = utcnow() - timedelta(days=7)
        snapshots_7 = [s for s in snapshots_30 if s.taken_at >= week_ago]

        growth_30 = compute_growth(snapshots_30, period_days=30)
        growth_7 = compute_growth(snapshots_7, period_days=7)

        posts_total = await self.posts.count(account.id)
        posts_30d = await self.posts.count(account.id, days=30)
        reactions_30d = await self.posts.reactions_sum(account.id, days=30)

        engagement = compute_engagement(
            posts=posts_30d,
            reactions_total=reactions_30d,
            subscribers=profile.subscribers,
        )

        daily = await self.posts.daily_counts(account.id, days=30)
        observed_since = account.connected_at
        history_days_observed = (
            (utcnow() - observed_since).days if observed_since else 0
        )

        rating = score_channel(
            ChannelRatingInput(
                profile=profile,
                growth_30d=growth_30,
                engagement=engagement,
                posts_30d=posts_30d,
                active_days_30d=len(daily),
                history_days=history_days_observed,
            )
        )
        await self.ratings.add(
            scope=RatingScope.CHANNEL,
            subject_id=account.id,
            account_id=account.id,
            score=rating.score,
            tier=rating.tier.key,
            data_quality=rating.data_quality,
            breakdown=rating.breakdown(),
        )

        return ChannelReport(
            account=account,
            profile=profile,
            growth_7d=growth_7,
            growth_30d=growth_30,
            engagement=engagement,
            rating=rating,
            posts_total=posts_total,
            posts_30d=posts_30d,
            snapshots_count=await self.snapshots.count(account.id),
            observed_since=observed_since,
            top_posts=await self.posts.top_by_reactions(account.id, limit=5),
            latest_posts=await self.posts.recent(account.id, limit=5),
        )

    async def _refresh_account(
        self, account: ConnectedAccount, profile: ChannelProfile
    ) -> None:
        account.title = profile.title
        account.username = profile.username
        account.description = profile.description
        account.last_checked_at = utcnow()
        await self._session.flush()

    async def verify_rights(self, account: ConnectedAccount) -> bool:
        """Перепроверяет права бота; при потере — помечает канал."""
        try:
            admin = await self._provider.check_admin(account.external_id)
        except ChannelAccessError as exc:
            account.bot_is_admin = False
            account.last_error = exc.reason_key
            await self._session.flush()
            return False
        account.bot_is_admin = admin.is_admin
        account.last_error = None if admin.is_admin else "error.not_admin"
        account.last_checked_at = utcnow()
        await self._session.flush()
        return admin.is_admin
