from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.db.models import ConnectedAccount, Platform


class AccountRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, account_id: int) -> ConnectedAccount | None:
        return await self.session.get(ConnectedAccount, account_id)

    async def get_owned(self, account_id: int, user_id: int) -> ConnectedAccount | None:
        """Доступ только к своим аккаунтам: защита от подбора id в callback_data."""
        return await self.session.scalar(
            sa.select(ConnectedAccount).where(
                ConnectedAccount.id == account_id,
                ConnectedAccount.user_id == user_id,
            )
        )

    async def list_for_user(
        self,
        user_id: int,
        *,
        platform: Platform = Platform.TELEGRAM,
        only_active: bool = True,
    ) -> list[ConnectedAccount]:
        query = sa.select(ConnectedAccount).where(
            ConnectedAccount.user_id == user_id,
            ConnectedAccount.platform == platform,
        )
        if only_active:
            query = query.where(ConnectedAccount.is_active.is_(True))
        result = await self.session.scalars(query.order_by(ConnectedAccount.id))
        return list(result)

    async def count_for_user(
        self, user_id: int, *, platform: Platform = Platform.TELEGRAM
    ) -> int:
        return int(
            await self.session.scalar(
                sa.select(sa.func.count())
                .select_from(ConnectedAccount)
                .where(
                    ConnectedAccount.user_id == user_id,
                    ConnectedAccount.platform == platform,
                    ConnectedAccount.is_active.is_(True),
                )
            )
            or 0
        )

    async def find_by_external(
        self, user_id: int, external_id: str, *, platform: Platform = Platform.TELEGRAM
    ) -> ConnectedAccount | None:
        return await self.session.scalar(
            sa.select(ConnectedAccount).where(
                ConnectedAccount.user_id == user_id,
                ConnectedAccount.platform == platform,
                ConnectedAccount.external_id == external_id,
            )
        )

    async def all_active(
        self, *, platform: Platform = Platform.TELEGRAM
    ) -> list[ConnectedAccount]:
        """Для фонового сборщика срезов."""
        result = await self.session.scalars(
            sa.select(ConnectedAccount).where(
                ConnectedAccount.platform == platform,
                ConnectedAccount.is_active.is_(True),
            )
        )
        return list(result)

    async def find_any_by_external(
        self, external_id: str, *, platform: Platform = Platform.TELEGRAM
    ) -> list[ConnectedAccount]:
        """Все привязки одного канала (канал может быть подключён разными людьми)."""
        result = await self.session.scalars(
            sa.select(ConnectedAccount).where(
                ConnectedAccount.platform == platform,
                ConnectedAccount.external_id == external_id,
                ConnectedAccount.is_active.is_(True),
            )
        )
        return list(result)

    def add(self, account: ConnectedAccount) -> ConnectedAccount:
        self.session.add(account)
        return account

    async def deactivate(self, account: ConnectedAccount) -> None:
        account.is_active = False
        await self.session.flush()
