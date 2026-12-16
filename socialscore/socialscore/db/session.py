"""Создание движка и фабрики сессий."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from socialscore.db.base import Base


def create_engine(url: str, *, echo: bool = False) -> AsyncEngine:
    kwargs: dict[str, object] = {"echo": echo, "future": True}
    if url.startswith("postgresql"):
        kwargs |= {"pool_size": 10, "max_overflow": 20, "pool_pre_ping": True}
    return create_async_engine(url, **kwargs)  # type: ignore[arg-type]


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


@asynccontextmanager
async def session_scope(
    factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    """Транзакция на время блока: commit при успехе, rollback при исключении."""
    async with factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        else:
            await session.commit()


async def create_all(engine: AsyncEngine) -> None:
    """Создать схему напрямую. Для тестов и локального старта; в проде — Alembic."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
