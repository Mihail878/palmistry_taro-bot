"""Журнал отправленных уведомлений.

Нужен не для истории ради истории, а чтобы не писать человеку
об одном и том же каждый час: перед отправкой смотрим, было ли
такое же уведомление по этому каналу недавно.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.db.base import utcnow
from socialscore.db.models import Notification, NotificationKind


class NotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(
        self,
        *,
        user_id: int,
        kind: NotificationKind,
        account_id: int | None = None,
        payload: dict | None = None,
        sent_at: datetime | None = None,
    ) -> Notification:
        notification = Notification(
            user_id=user_id,
            account_id=account_id,
            kind=kind,
            payload=payload,
            sent_at=sent_at,
        )
        self.session.add(notification)
        await self.session.flush()
        return notification

    async def sent_recently(
        self,
        *,
        user_id: int,
        kind: NotificationKind,
        account_id: int | None,
        within_hours: int,
        now: datetime | None = None,
    ) -> bool:
        """Было ли такое же уведомление **доставлено** за ``within_hours`` часов.

        Считаются только отправленные: запись создаётся до отправки, и
        если отправка сорвалась, молчать сутки из-за сетевого сбоя
        нельзя — владелец просто не узнал бы о скачке подписчиков.
        """
        since = (now or utcnow()) - timedelta(hours=within_hours)
        query = (
            sa.select(sa.func.count())
            .select_from(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.kind == kind,
                Notification.created_at >= since,
                Notification.sent_at.is_not(None),
            )
        )
        query = query.where(
            Notification.account_id.is_(None)
            if account_id is None
            else Notification.account_id == account_id
        )
        return bool(await self.session.scalar(query))

    async def mark_sent(self, notification: Notification) -> None:
        notification.sent_at = utcnow()
        await self.session.flush()

    async def drop(self, notification: Notification) -> None:
        """Убрать бронь, которая так и не ушла, чтобы не копить мусор."""
        await self.session.delete(notification)
        await self.session.flush()

    async def recent_for_user(
        self, user_id: int, *, limit: int = 20
    ) -> list[Notification]:
        result = await self.session.scalars(
            sa.select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
            .limit(limit)
        )
        return list(result)
