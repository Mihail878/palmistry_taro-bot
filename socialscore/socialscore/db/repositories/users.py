from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.db.base import utcnow
from socialscore.db.models import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_telegram_id(self, telegram_id: int) -> User | None:
        return await self.session.scalar(
            sa.select(User).where(User.telegram_id == telegram_id)
        )

    async def get_or_create(
        self,
        telegram_id: int,
        *,
        username: str | None = None,
        first_name: str | None = None,
        last_name: str | None = None,
        is_premium: bool | None = None,
        default_locale: str = "ru",
    ) -> tuple[User, bool]:
        """Возвращает (пользователь, создан_ли_сейчас)."""
        user = await self.get_by_telegram_id(telegram_id)
        created = False
        if user is None:
            user = User(
                telegram_id=telegram_id,
                username=username,
                first_name=first_name,
                last_name=last_name,
                is_premium=is_premium,
                locale=default_locale,
            )
            self.session.add(user)
            created = True
        else:
            user.username = username
            user.first_name = first_name
            user.last_name = last_name
            if is_premium is not None:
                user.is_premium = is_premium
            # Раз от человека пришёл апдейт, бот у него не заблокирован.
            user.is_blocked = False
        user.last_seen_at = utcnow()
        await self.session.flush()
        return user, created

    async def set_locale(self, user: User, locale: str) -> None:
        user.locale = locale
        await self.session.flush()

    async def set_notifications(self, user: User, enabled: bool) -> None:
        user.notifications_enabled = enabled
        await self.session.flush()

    async def set_blocked(self, user: User, blocked: bool) -> bool:
        """Отмечает, заблокирован ли бот. Возвращает True, если состояние изменилось."""
        if user.is_blocked == blocked:
            return False
        user.is_blocked = blocked
        await self.session.flush()
        return True
