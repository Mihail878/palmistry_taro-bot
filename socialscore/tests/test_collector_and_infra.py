"""Фоновый сборщик, безопасность, платежи, конфигурация, графики."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from socialscore.analytics.series import DailyPoint
from socialscore.charts import (
    render_comparison_chart,
    render_posting_activity_chart,
    render_rating_gauge,
    render_subscribers_chart,
)
from socialscore.config import PaymentsProvider, Settings
from socialscore.core.errors import ChannelAccessError, ConfigurationError
from socialscore.core.security import (
    SecretBox,
    constant_time_equals,
    webhook_secret_from_token,
)
from socialscore.db.models import ConnectedAccount, Plan, Platform, User
from socialscore.db.repositories import SnapshotRepository, SubscriptionRepository
from socialscore.payments import PaymentService, limits_for
from socialscore.services import SnapshotCollector
from tests.conftest import FakeChannelProvider

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


# ── сборщик срезов ─────────────────────────────────────────────────
async def _seed_account(factory) -> int:
    async with factory() as db:
        user = User(telegram_id=1, locale="ru")
        db.add(user)
        await db.flush()
        account = ConnectedAccount(
            user_id=user.id,
            platform=Platform.TELEGRAM,
            external_id="-1001234567890",
            title="Демо",
            bot_is_admin=True,
            connected_at=datetime.now(UTC),
        )
        db.add(account)
        await db.flush()
        await db.commit()
        return account.id


async def test_collector_writes_a_snapshot(session_factory, settings: Settings) -> None:
    account_id = await _seed_account(session_factory)
    collector = SnapshotCollector(session_factory, FakeChannelProvider(), settings)

    assert await collector.run_once() == 1

    async with session_factory() as db:
        snapshots = await SnapshotRepository(db).series(account_id, days=1)
        assert [s.subscribers for s in snapshots] == [12_000]


async def test_collector_skips_fresh_snapshots(
    session_factory, settings: Settings
) -> None:
    """Повторный проход внутри интервала не плодит лишние срезы."""
    await _seed_account(session_factory)
    collector = SnapshotCollector(session_factory, FakeChannelProvider(), settings)

    assert await collector.run_once() == 1
    assert await collector.run_once() == 0


async def test_collector_marks_lost_access_without_writing_zero(
    session_factory, settings: Settings
) -> None:
    """Потеря прав не должна выглядеть как падение подписчиков до нуля."""
    account_id = await _seed_account(session_factory)
    provider = FakeChannelProvider(error=ChannelAccessError("error.bot_not_in_chat"))
    collector = SnapshotCollector(session_factory, provider, settings)

    assert await collector.run_once() == 0

    async with session_factory() as db:
        assert await SnapshotRepository(db).count(account_id) == 0
        account = await db.get(ConnectedAccount, account_id)
        assert account.bot_is_admin is False
        assert account.last_error == "error.bot_not_in_chat"


async def test_collector_purges_old_snapshots(
    session_factory, settings: Settings
) -> None:
    account_id = await _seed_account(session_factory)
    async with session_factory() as db:
        await SnapshotRepository(db).add(
            account_id,
            subscribers=1,
            taken_at=datetime.now(UTC) - timedelta(days=500),
        )
        await db.commit()

    collector = SnapshotCollector(session_factory, FakeChannelProvider(), settings)
    await collector.run_once()

    async with session_factory() as db:
        remaining = await SnapshotRepository(db).series(account_id, days=3650)
        assert all(
            s.taken_at > datetime.now(UTC) - timedelta(days=400) for s in remaining
        )


# ── безопасность ───────────────────────────────────────────────────
def test_secret_box_round_trip() -> None:
    from cryptography.fernet import Fernet

    box = SecretBox(Fernet.generate_key().decode())
    encrypted = box.encrypt("очень секретный токен")

    assert encrypted != "очень секретный токен"
    assert box.decrypt(encrypted) == "очень секретный токен"


def test_secret_box_requires_a_key() -> None:
    with pytest.raises(ConfigurationError) as exc:
        SecretBox("")
    assert "SECRET_ENCRYPTION_KEY" in str(exc.value)


def test_secret_box_rejects_foreign_key() -> None:
    from cryptography.fernet import Fernet

    encrypted = SecretBox(Fernet.generate_key().decode()).encrypt("данные")
    other = SecretBox(Fernet.generate_key().decode())
    with pytest.raises(ConfigurationError):
        other.decrypt(encrypted)


def test_webhook_secret_is_deterministic_and_valid() -> None:
    import re

    secret = webhook_secret_from_token("123:ABC")
    assert secret == webhook_secret_from_token("123:ABC")
    assert secret != webhook_secret_from_token("123:ABD")
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,256}", secret)


def test_constant_time_equals() -> None:
    assert constant_time_equals("abc", "abc")
    assert not constant_time_equals("abc", "abd")


# ── платежи ────────────────────────────────────────────────────────
async def test_payments_disabled_by_default(
    session, settings: Settings, user: User
) -> None:
    service = PaymentService(settings, SubscriptionRepository(session))
    assert service.enabled is False
    assert service.build_intent(user.telegram_id) is None


async def test_stars_intent_is_built_when_enabled(session, user: User) -> None:
    settings = Settings(
        _env_file=None,
        bot_token="1:x",
        payments_provider=PaymentsProvider.TELEGRAM_STARS,
        pro_price_stars=499,
    )
    intent = PaymentService(settings, SubscriptionRepository(session)).build_intent(
        user.telegram_id
    )
    assert intent is not None
    assert intent.currency == "XTR"
    assert intent.amount == 499
    assert intent.provider_token == ""


def test_provider_token_mode_requires_a_token() -> None:
    with pytest.raises(ValueError, match="PAYMENTS_PROVIDER_TOKEN"):
        Settings(
            _env_file=None,
            bot_token="1:x",
            payments_provider=PaymentsProvider.PROVIDER_TOKEN,
        )


async def test_activate_pro_is_idempotent(session, user: User) -> None:
    settings = Settings(_env_file=None, bot_token="1:x")
    repo = SubscriptionRepository(session)
    service = PaymentService(settings, repo)

    assert await service.activate_pro(user.id, external_payment_id="charge-1") is True
    assert await service.activate_pro(user.id, external_payment_id="charge-1") is False
    assert await repo.current_plan(user.id) is Plan.PRO


def test_plan_limits_follow_settings() -> None:
    settings = Settings(
        _env_file=None, bot_token="1:x", free_max_channels=2, pro_max_channels=25
    )
    assert limits_for(Plan.FREE, settings).max_channels == 2
    assert limits_for(Plan.PRO, settings).max_channels == 25
    assert limits_for(Plan.FREE, settings).comparison is False
    assert limits_for(Plan.PRO, settings).comparison is True


# ── конфигурация ───────────────────────────────────────────────────
def test_admin_ids_parse_from_comma_separated_string() -> None:
    settings = Settings(_env_file=None, bot_token="1:x", bot_admin_ids="1, 2,3")
    assert settings.bot_admin_ids == [1, 2, 3]


def test_database_url_overrides_discrete_settings() -> None:
    settings = Settings(
        _env_file=None,
        bot_token="1:x",
        postgres_host="ignored",
        database_url="postgresql+asyncpg://u:p@db:5432/x",
    )
    assert settings.sqlalchemy_url == "postgresql+asyncpg://u:p@db:5432/x"
    assert settings.alembic_url == "postgresql+psycopg2://u:p@db:5432/x"


def test_token_is_not_leaked_by_repr() -> None:
    settings = Settings(_env_file=None, bot_token="123:SECRET")
    assert "SECRET" not in repr(settings)
    assert settings.bot_token.get_secret_value() == "123:SECRET"


# ── графики ────────────────────────────────────────────────────────
async def test_charts_render_png() -> None:
    base = datetime(2026, 11, 16, tzinfo=UTC).date()
    points = [DailyPoint(base + timedelta(days=i), 1000 + i * 10) for i in range(14)]

    subscribers = await render_subscribers_chart(
        points, title="@demo", period_label="14 дней"
    )
    gauge = await render_rating_gauge(
        642, tier_key="pro", title="SocialScore", subtitle="Pro", max_possible=800
    )
    activity = await render_posting_activity_chart(
        [(base + timedelta(days=i), i % 3) for i in range(14)],
        title="@demo",
        period_label="14 дней",
    )
    comparison = await render_comparison_chart(
        ["Подписчики", "Рейтинг"], [100.0, 80.0], [60.0, 100.0],
        left_name="@a", right_name="@b", title="Сравнение",
    )

    for png in (subscribers, gauge, activity, comparison):
        assert png.startswith(PNG_MAGIC)
        assert len(png) > 5_000


async def test_gauge_handles_edges() -> None:
    for score in (0, 1000):
        png = await render_rating_gauge(
            score, tier_key="beginner", title="t", subtitle="s", max_possible=None
        )
        assert png.startswith(PNG_MAGIC)
