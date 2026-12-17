"""Общие фикстуры тестов.

Тесты не ходят в сеть и не требуют Telegram: провайдеры подменяются
фейками, база — SQLite в памяти с той же схемой SQLAlchemy.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.config import Settings
from socialscore.db.base import Base
from socialscore.db.models import ConnectedAccount, Plan, Platform, User
from socialscore.db.session import create_engine, create_session_factory
from socialscore.integrations.base import AdminCheck, ChannelProfile
from socialscore.payments.plans import limits_for
from socialscore.services import UserContext


@pytest.fixture(scope="session")
def wired_dispatcher():
    """Диспетчер со всеми роутерами — один на весь прогон.

    Роутеры aiogram объявлены на уровне модулей и не могут быть
    привязаны к двум диспетчерам, поэтому фикстура общая.
    ``middleware._factory`` подставляется в тестах, которым нужна база.
    """
    from aiogram import Dispatcher
    from aiogram.fsm.storage.memory import MemoryStorage

    from socialscore.bot.handlers import register_handlers
    from socialscore.bot.middlewares import ContextMiddleware

    wiring_settings = Settings(
        _env_file=None,
        bot_token="5000000:TEST",
        database_url="sqlite+aiosqlite:///:memory:",
        snapshot_interval_minutes=60,
    )
    dp = Dispatcher(storage=MemoryStorage(), settings=wiring_settings)
    middleware = ContextMiddleware(session_factory=None, settings=wiring_settings)
    for observer in (
        dp.message,
        dp.callback_query,
        dp.channel_post,
        dp.message_reaction_count,
        dp.my_chat_member,
    ):
        observer.middleware(middleware)
    register_handlers(dp)
    return dp, middleware


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        bot_token="123:TEST",
        database_url="sqlite+aiosqlite:///:memory:",
        secret_encryption_key="",
        snapshot_interval_minutes=60,
        free_max_channels=1,
        pro_max_channels=10,
    )


@pytest.fixture
async def session(settings: Settings) -> AsyncIterator[AsyncSession]:
    engine = create_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)
    async with factory() as db:
        yield db
    await engine.dispose()


@pytest.fixture
async def session_factory(tmp_path):
    """Фабрика сессий поверх файловой SQLite.

    Нужна там, где код открывает собственную сессию (фоновый сборщик):
    у ``:memory:`` каждое соединение — своя база.
    """
    engine = create_engine(f"sqlite+aiosqlite:///{tmp_path / 'test.sqlite3'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield create_session_factory(engine)
    await engine.dispose()


@pytest.fixture
async def user(session: AsyncSession) -> User:
    record = User(telegram_id=777000, username="tester", first_name="Тест", locale="ru")
    session.add(record)
    await session.flush()
    return record


@pytest.fixture
async def context(user: User, settings: Settings) -> UserContext:
    return UserContext(
        user=user,
        plan=Plan.FREE,
        limits=limits_for(Plan.FREE, settings),
        channels_count=0,
    )


@pytest.fixture
async def pro_context(user: User, settings: Settings) -> UserContext:
    return UserContext(
        user=user,
        plan=Plan.PRO,
        limits=limits_for(Plan.PRO, settings),
        channels_count=0,
    )


@pytest.fixture
async def account(session: AsyncSession, user: User) -> ConnectedAccount:
    record = ConnectedAccount(
        user_id=user.id,
        platform=Platform.TELEGRAM,
        external_id="-1001234567890",
        username="demo_channel",
        title="Демо-канал",
        description="Описание канала длиной больше двадцати символов",
        bot_is_admin=True,
        connected_at=datetime.now(UTC) - timedelta(days=40),
    )
    session.add(record)
    await session.flush()
    return record


# ── фейковые провайдеры ────────────────────────────────────────────
class FakeChannelProvider:
    """Повторяет контракт TelegramChannelProvider без сети."""

    platform = Platform.TELEGRAM

    def __init__(
        self,
        *,
        profile: ChannelProfile | None = None,
        admin: AdminCheck | None = None,
        error: Exception | None = None,
    ) -> None:
        self.profile = profile or ChannelProfile(
            external_id="-1001234567890",
            title="Демо-канал",
            username="demo_channel",
            description="Описание канала длиной больше двадцати символов",
            subscribers=12_000,
            has_photo=True,
            max_reaction_count=11,
        )
        self.admin = admin or AdminCheck(
            is_admin=True, status="administrator", can_post_messages=True
        )
        self.error = error
        self.calls: list[str] = []

    async def check_admin(self, external_id: str) -> AdminCheck:
        self.calls.append(f"check_admin:{external_id}")
        if self.error:
            raise self.error
        return self.admin

    async def fetch_profile(self, external_id: str) -> ChannelProfile:
        self.calls.append(f"fetch_profile:{external_id}")
        if self.error:
            raise self.error
        return self.profile

    async def fetch_subscribers(self, external_id: str) -> int | None:
        self.calls.append(f"fetch_subscribers:{external_id}")
        if self.error:
            raise self.error
        return self.profile.subscribers

    @staticmethod
    def normalize_input(raw: str) -> str:
        from socialscore.integrations.telegram import TelegramChannelProvider

        return TelegramChannelProvider.normalize_input(raw)

    def capabilities(self) -> dict:
        from socialscore.core.capabilities import CHANNEL_CAPABILITIES

        return CHANNEL_CAPABILITIES


@pytest.fixture
def fake_channel_provider() -> FakeChannelProvider:
    return FakeChannelProvider()
