"""Уведомления о резких изменениях (функция тарифа PRO).

Бот не присылает сводку «всё по-прежнему»: он пишет только тогда,
когда произошло что-то, на что владелец канала захотел бы посмотреть.
Поводы берутся из данных, которые у бота уже есть, — ничего не
домысливается и не предсказывается.

Чтобы одно и то же событие не превращалось в поток сообщений,
каждое отправленное уведомление пишется в таблицу ``notifications``
и следующее такого же вида по тому же каналу придёт не раньше,
чем через ``ALERT_COOLDOWN_HOURS`` часов.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.config import Settings
from socialscore.core.format import esc, fmt_int, fmt_percent, fmt_signed
from socialscore.db.base import utcnow
from socialscore.db.models import (
    ConnectedAccount,
    Notification,
    NotificationKind,
    RatingScope,
    Subscription,
)
from socialscore.db.repositories import (
    NotificationRepository,
    RatingRepository,
    SnapshotRepository,
)
from socialscore.locales import Translator
from socialscore.ratings.tiers import tier_for


@dataclass(frozen=True, slots=True)
class Val:
    """Число вместе со способом его показать.

    Уведомление собирается заранее, а язык получателя известен только
    в момент отправки. Поэтому в параметры кладётся не готовая строка,
    а значение и вид оформления: разделители разрядов и знак процента
    в русском и английском разные.
    """

    value: float | None
    kind: str = "int"
    """``int`` — количество, ``signed`` — изменение, ``percent`` — доля."""

    def render(self, locale: str) -> str:
        if self.kind == "signed":
            return fmt_signed(self.value, locale)
        if self.kind == "percent":
            return fmt_percent(self.value, locale=locale, signed=True)
        return fmt_int(self.value, locale)


@dataclass(frozen=True, slots=True)
class Alert:
    """Готовое к отправке событие. Текст собирается по ключу локали."""

    kind: NotificationKind
    text_key: str
    params: dict[str, object] = field(default_factory=dict)
    account_id: int | None = None
    payload: dict | None = None

    def render(self, tr: Translator) -> str:
        """Текст уведомления на языке получателя.

        Строки экранируются обязательно: в названии канала может стоять
        «&» или «<», и неэкранированное оно ломает разбор HTML —
        Telegram отказывается отправить такое сообщение целиком, то
        есть владелец просто не получит уведомление.
        """
        ready: dict[str, str] = {}
        for name, value in self.params.items():
            if isinstance(value, Val):
                ready[name] = value.render(tr.locale)
            elif isinstance(value, str):
                ready[name] = esc(value)
            else:
                ready[name] = str(value)
        return tr(self.text_key, **ready)


class AlertService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self._settings = settings
        self.log = NotificationRepository(session)
        self.snapshots = SnapshotRepository(session)
        self.ratings = RatingRepository(session)

    # ── поводы ───────────────────────────────────────────────────────
    async def growth_alert(
        self, account: ConnectedAccount, *, now: datetime | None = None
    ) -> Alert | None:
        """Скачок или провал подписчиков за сутки.

        Порог задан в процентах, но у совсем маленького канала процент
        прыгает от пары человек, поэтому есть и нижняя граница размера.
        """
        moment = now or utcnow()
        latest = await self.snapshots.latest(account.id)
        if latest is None or latest.subscribers is None:
            return None
        if latest.subscribers < self._settings.alert_min_subscribers:
            return None

        baseline = await self.snapshots.first_at_or_before(
            account.id, moment - timedelta(days=1)
        )
        if baseline is None or not baseline.subscribers:
            return None

        delta = latest.subscribers - baseline.subscribers
        if delta == 0:
            return None
        percent = delta / baseline.subscribers * 100.0
        if abs(percent) < self._settings.alert_growth_percent:
            return None

        grew = delta > 0
        return Alert(
            kind=NotificationKind.GROWTH_SPIKE if grew else NotificationKind.GROWTH_DROP,
            text_key="alert.growth_spike" if grew else "alert.growth_drop",
            params={
                "title": account.public_name,
                "delta": Val(delta, "signed"),
                "percent": Val(percent, "percent"),
                "subscribers": Val(latest.subscribers),
            },
            account_id=account.id,
            payload={
                "from": baseline.subscribers,
                "to": latest.subscribers,
                "percent": round(percent, 2),
            },
        )

    async def rating_alert(self, account: ConnectedAccount) -> Alert | None:
        """Переход канала на другой уровень SocialScore.

        Сравниваются два последних сохранённых расчёта. Шум внутри
        одного уровня поводом не считается: важен именно переход.
        """
        history = await self.ratings.history(RatingScope.CHANNEL, account.id, limit=2)
        if len(history) < 2:
            return None
        previous, current = history[-2], history[-1]
        if previous.tier == current.tier:
            return None

        went_up = current.score > previous.score
        return Alert(
            kind=NotificationKind.RATING_CHANGE,
            text_key="alert.rating_up" if went_up else "alert.rating_down",
            params={
                "title": account.public_name,
                "score": current.score,
                "tier": tier_for(current.score).title,
                "was": tier_for(previous.score).title,
            },
            account_id=account.id,
            payload={"from": previous.score, "to": current.score},
        )

    def subscription_alert(
        self, subscription: Subscription | None, *, now: datetime | None = None
    ) -> Alert | None:
        """Напоминание о скором окончании PRO."""
        if subscription is None or subscription.expires_at is None:
            return None
        moment = now or utcnow()
        left = subscription.expires_at - moment
        if left <= timedelta(0):
            return None
        if left > timedelta(days=self._settings.alert_subscription_days):
            return None
        days = max(1, math.ceil(left / timedelta(days=1)))
        return Alert(
            kind=NotificationKind.SUBSCRIPTION_EXPIRING,
            text_key="alert.subscription_expiring",
            params={"days": days},
            payload={"expires_at": subscription.expires_at.isoformat()},
        )

    # ── отправка ─────────────────────────────────────────────────────
    async def claim(
        self, user_id: int, alert: Alert, *, now: datetime | None = None
    ) -> Notification | None:
        """Резервирует уведомление, если такое же не отправлялось недавно.

        Запись создаётся до отправки, чтобы два прохода подряд не
        прислали одно и то же. Если отправка сорвётся, бронь снимается
        (``NotificationRepository.drop``) и повод остаётся живым: окно
        антиповтора считается по доставленным, а не по попыткам.
        """
        if await self.log.sent_recently(
            user_id=user_id,
            kind=alert.kind,
            account_id=alert.account_id,
            within_hours=self._settings.alert_cooldown_hours,
            now=now,
        ):
            return None
        return await self.log.add(
            user_id=user_id,
            kind=alert.kind,
            account_id=alert.account_id,
            payload=alert.payload,
        )
