"""Фоновый сборщик, безопасность, платежи, конфигурация, графики."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy as sa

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
from socialscore.db.models import (
    ConnectedAccount,
    Notification,
    Plan,
    Platform,
    Subscription,
    SubscriptionStatus,
    User,
)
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


# ── рассылка уведомлений ───────────────────────────────────────────
class _RecordingBot:
    """Запоминает, что и кому отправили, вместо похода в Telegram."""

    def __init__(self) -> None:
        self.sent: list[tuple[int, str]] = []

    async def send_message(self, chat_id: int, text: str, **_: object) -> None:
        self.sent.append((chat_id, text))


async def _seed_pro_user(factory, *, notifications: bool = True) -> tuple[int, int]:
    async with factory() as db:
        user = User(telegram_id=555, locale="ru", notifications_enabled=notifications)
        db.add(user)
        await db.flush()
        db.add(
            Subscription(
                user_id=user.id,
                plan=Plan.PRO,
                status=SubscriptionStatus.ACTIVE,
                starts_at=datetime.now(UTC) - timedelta(days=1),
                expires_at=datetime.now(UTC) + timedelta(days=100),
            )
        )
        account = ConnectedAccount(
            user_id=user.id,
            platform=Platform.TELEGRAM,
            external_id="-1001234567890",
            title="Демо",
            bot_is_admin=True,
            connected_at=datetime.now(UTC) - timedelta(days=10),
        )
        db.add(account)
        await db.flush()
        snapshots = SnapshotRepository(db)
        await snapshots.add(
            account.id,
            subscribers=10_000,
            taken_at=datetime.now(UTC) - timedelta(days=1, hours=1),
        )
        await db.commit()
        return user.id, account.id


async def test_pro_user_is_told_about_a_spike(
    session_factory, settings: Settings
) -> None:
    await _seed_pro_user(session_factory)
    collector = SnapshotCollector(session_factory, FakeChannelProvider(), settings)
    bot = _RecordingBot()

    await collector.run_once()  # фейковый провайдер отдаёт 12 000 против 10 000
    sent = await collector.notify_once(bot)

    assert sent == 1
    chat_id, text = bot.sent[0]
    assert chat_id == 555
    assert "+2" in text and "12" in text


async def test_alert_is_not_repeated_on_the_next_pass(
    session_factory, settings: Settings
) -> None:
    await _seed_pro_user(session_factory)
    collector = SnapshotCollector(session_factory, FakeChannelProvider(), settings)
    bot = _RecordingBot()

    await collector.run_once()
    assert await collector.notify_once(bot) == 1
    assert await collector.notify_once(bot) == 0, "то же событие — второй раз молчим"
    assert len(bot.sent) == 1


class _FlakyBot(_RecordingBot):
    """Падает на первых ``fail_times`` отправках, потом работает."""

    def __init__(self, fail_times: int = 1) -> None:
        super().__init__()
        self.left = fail_times
        self.attempts = 0

    async def send_message(self, chat_id: int, text: str, **kw: object) -> None:
        self.attempts += 1
        if self.left > 0:
            self.left -= 1
            raise TimeoutError("сеть моргнула")
        await super().send_message(chat_id, text, **kw)


async def test_spike_survives_a_failed_send(session_factory, settings: Settings) -> None:
    """Сбой сети не должен украсть уведомление на сутки.

    Окно антиповтора — 24 часа. Раньше запись о попытке создавалась до
    отправки и закрывала повод независимо от того, дошло сообщение или
    нет: один таймаут означал сутки тишины.
    """
    await _seed_pro_user(session_factory)
    collector = SnapshotCollector(session_factory, FakeChannelProvider(), settings)
    await collector.run_once()

    bot = _FlakyBot(fail_times=1)
    assert await collector.notify_once(bot) == 0, "отправка упала — ничего не доставлено"
    assert bot.sent == []

    assert await collector.notify_once(bot) == 1, "следующий проход обязан повторить"
    assert bot.attempts == 2
    chat_id, text = bot.sent[0]
    assert chat_id == 555
    assert "+2" in text

    assert await collector.notify_once(bot) == 0, "а вот теперь — сутки тишины"


async def test_failed_send_leaves_no_phantom_record(
    session_factory, settings: Settings
) -> None:
    """Несостоявшаяся отправка не должна оставлять запись в журнале."""
    await _seed_pro_user(session_factory)
    collector = SnapshotCollector(session_factory, FakeChannelProvider(), settings)
    await collector.run_once()
    await collector.notify_once(_FlakyBot(fail_times=5))

    async with session_factory() as db:
        rows = await db.scalars(sa.select(Notification))
        assert list(rows) == []


async def test_free_user_gets_no_alerts(session_factory, settings: Settings) -> None:
    """Уведомления входят в PRO; бесплатному тарифу бот не пишет."""
    async with session_factory() as db:
        user = User(telegram_id=556, locale="ru", notifications_enabled=True)
        db.add(user)
        await db.flush()
        account = ConnectedAccount(
            user_id=user.id,
            platform=Platform.TELEGRAM,
            external_id="-1001234567890",
            title="Демо",
            bot_is_admin=True,
            connected_at=datetime.now(UTC) - timedelta(days=10),
        )
        db.add(account)
        await db.flush()
        await SnapshotRepository(db).add(
            account.id,
            subscribers=10_000,
            taken_at=datetime.now(UTC) - timedelta(days=1, hours=1),
        )
        await db.commit()

    collector = SnapshotCollector(session_factory, FakeChannelProvider(), settings)
    bot = _RecordingBot()
    await collector.run_once()
    assert await collector.notify_once(bot) == 0
    assert bot.sent == []


async def test_disabled_notifications_are_respected(
    session_factory, settings: Settings
) -> None:
    await _seed_pro_user(session_factory, notifications=False)
    collector = SnapshotCollector(session_factory, FakeChannelProvider(), settings)
    bot = _RecordingBot()
    await collector.run_once()
    assert await collector.notify_once(bot) == 0
