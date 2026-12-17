"""Фоновый сбор срезов статистики и рассылка уведомлений.

Bot API не хранит историю канала, поэтому динамику мы строим сами:
раз в ``SNAPSHOT_INTERVAL_MINUTES`` минут опрашиваем каждый активный
канал и записываем число подписчиков.

Сразу после среза проверяем поводы для уведомлений. Это делается
только для владельцев с тарифом PRO и включёнными уведомлениями —
у остальных лишних запросов к Telegram не возникает.
"""

from __future__ import annotations

import asyncio
import contextlib
from datetime import timedelta

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from socialscore.config import Settings
from socialscore.core.errors import ChannelAccessError
from socialscore.core.logging import get_logger
from socialscore.db.base import utcnow
from socialscore.db.models import ConnectedAccount, Plan, User
from socialscore.db.repositories import (
    AccountRepository,
    PostRepository,
    SnapshotRepository,
    UserRepository,
)
from socialscore.db.session import session_scope
from socialscore.integrations.telegram import TelegramChannelProvider
from socialscore.locales import Translator
from socialscore.services.alert_service import Alert, AlertService
from socialscore.services.channel_service import ChannelService
from socialscore.services.user_service import UserService

logger = get_logger(__name__)


class SnapshotCollector:
    """Периодическая задача: срез подписчиков по каждому каналу."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        provider: TelegramChannelProvider,
        settings: Settings,
        bot: Bot | None = None,
    ) -> None:
        self._factory = session_factory
        self._provider = provider
        self._settings = settings
        self._bot = bot
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop(), name="snapshot-collector")
            logger.info(
                "collector_started",
                interval_minutes=self._settings.snapshot_interval_minutes,
            )

    async def stop(self) -> None:
        if self._task is None:
            return
        self._task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await self._task
        self._task = None
        logger.info("collector_stopped")

    async def _loop(self) -> None:
        interval = self._settings.snapshot_interval_minutes * 60
        while True:
            try:
                await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception("collector_iteration_failed", error=str(exc))
            await asyncio.sleep(interval)

    async def run_once(self) -> int:
        """Один проход по всем активным каналам. Возвращает число срезов."""
        taken = 0
        async with session_scope(self._factory) as session:
            accounts = await AccountRepository(session).all_active()
            snapshots = SnapshotRepository(session)
            posts = PostRepository(session)
            due_before = utcnow() - timedelta(
                minutes=self._settings.snapshot_interval_minutes
            )

            for account in accounts:
                latest = await snapshots.latest(account.id)
                if latest is not None and latest.taken_at > due_before:
                    continue  # срез ещё свежий

                try:
                    subscribers = await self._provider.fetch_subscribers(
                        account.external_id
                    )
                except ChannelAccessError as exc:
                    account.bot_is_admin = False
                    account.last_error = exc.reason_key
                    logger.warning(
                        "snapshot_access_lost",
                        account_id=account.id,
                        reason=exc.reason_key,
                    )
                    continue

                await snapshots.add(
                    account.id,
                    subscribers=subscribers,
                    posts_total=await posts.count(account.id),
                    reactions_total=await posts.reactions_sum(account.id),
                )
                account.last_checked_at = utcnow()
                taken += 1

            removed = await snapshots.purge_older_than(
                self._settings.snapshot_retention_days
            )
            if removed:
                logger.info("snapshots_purged", removed=removed)

        logger.info("snapshots_taken", count=taken)

        if self._bot is not None:
            sent = await self.notify_once(self._bot)
            if sent:
                logger.info("alerts_sent", count=sent)
        return taken

    # ── уведомления ──────────────────────────────────────────────────
    async def notify_once(self, bot: Bot) -> int:
        """Проверяет поводы для уведомлений и рассылает их. Возвращает число отправленных."""
        sent = 0
        async with session_scope(self._factory) as session:
            users = UserService(session, self._settings)
            alerts = AlertService(session, self._settings)
            accounts_repo = AccountRepository(session)

            by_user: dict[int, list[ConnectedAccount]] = {}
            for account in await accounts_repo.all_active():
                by_user.setdefault(account.user_id, []).append(account)

            for user_id, accounts in by_user.items():
                owner = await session.get(User, user_id)
                if owner is None or owner.is_blocked or not owner.notifications_enabled:
                    continue
                context = await users.context(owner)
                if not context.limits.alerts or context.plan is not Plan.PRO:
                    continue

                found: list[Alert] = []
                subscription = alerts.subscription_alert(context.subscription)
                if subscription is not None:
                    found.append(subscription)

                channels = ChannelService(session, self._provider, self._settings)
                for account in accounts:
                    growth = await alerts.growth_alert(account)
                    if growth is not None:
                        found.append(growth)
                    # Свежий расчёт рейтинга — иначе сравнивать не с чем.
                    try:
                        await channels.build_report(account, context)
                    except ChannelAccessError as exc:
                        logger.info(
                            "alert_report_skipped",
                            account_id=account.id,
                            reason=exc.reason_key,
                        )
                        continue
                    rating = await alerts.rating_alert(account)
                    if rating is not None:
                        found.append(rating)

                sent += await self._deliver(bot, owner, found, alerts)

        return sent

    async def _deliver(
        self, bot: Bot, owner: User, found: list[Alert], alerts: AlertService
    ) -> int:
        tr = Translator(owner.locale)
        sent = 0
        for alert in found:
            claimed = await alerts.claim(owner.id, alert)
            if claimed is None:
                continue  # такое же уведомление уже уходило недавно
            try:
                await bot.send_message(
                    owner.telegram_id,
                    alert.render(tr),
                    parse_mode="HTML",
                )
            except TelegramForbiddenError:
                # Событие о блокировке могло потеряться — отмечаем по факту.
                await alerts.log.drop(claimed)
                await UserRepository(alerts.session).set_blocked(owner, True)
                logger.info("alert_blocked", user_id=owner.id)
                break
            except Exception as exc:  # noqa: BLE001 - сеть, лимиты, что угодно
                # Бронь снимается, иначе сетевой сбой похоронил бы повод
                # до конца окна антиповтора — это сутки.
                await alerts.log.drop(claimed)
                logger.info("alert_send_failed", user_id=owner.id, error=str(exc))
                continue
            await alerts.log.mark_sent(claimed)
            sent += 1
        return sent
