"""Фоновый сбор срезов статистики.

Bot API не хранит историю канала, поэтому динамику мы строим сами:
раз в ``SNAPSHOT_INTERVAL_MINUTES`` минут опрашиваем каждый активный
канал и записываем число подписчиков.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from socialscore.config import Settings
from socialscore.core.errors import ChannelAccessError
from socialscore.core.logging import get_logger
from socialscore.db.base import utcnow
from socialscore.db.repositories import AccountRepository, PostRepository, SnapshotRepository
from socialscore.db.session import session_scope
from socialscore.integrations.telegram import TelegramChannelProvider

logger = get_logger(__name__)


class SnapshotCollector:
    """Периодическая задача: срез подписчиков по каждому каналу."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        provider: TelegramChannelProvider,
        settings: Settings,
    ) -> None:
        self._factory = session_factory
        self._provider = provider
        self._settings = settings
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
        try:
            await self._task
        except asyncio.CancelledError:
            pass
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
        return taken
