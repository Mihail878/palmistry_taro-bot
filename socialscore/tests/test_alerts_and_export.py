"""Уведомления о резких изменениях и выгрузка CSV — функции тарифа PRO.

Обе появились потому, что карточка PRO их обещала, а кода не было.
Поэтому здесь же лежит проверка, что ни один флаг тарифа не остаётся
обещанием без реализации.
"""

from __future__ import annotations

import ast
import csv
import io
import pathlib
from dataclasses import fields
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.config import Settings
from socialscore.db.models import (
    ConnectedAccount,
    NotificationKind,
    Plan,
    RatingScope,
    Subscription,
    SubscriptionStatus,
    User,
)
from socialscore.db.repositories import (
    NotificationRepository,
    PostRepository,
    RatingRepository,
    SnapshotRepository,
)
from socialscore.exporters import build_channel_csv
from socialscore.exporters.csv_report import BOM, DELIMITER
from socialscore.payments.plans import PLAN_LIMITS, PlanLimits
from socialscore.services.alert_service import AlertService
from socialscore.services.channel_service import ChannelService

NOW = datetime(2026, 12, 16, 22, tzinfo=UTC)


async def _snapshots(
    session: AsyncSession, account: ConnectedAccount, pairs: list[tuple[int, int]]
) -> None:
    """pairs: (сколько дней назад, подписчиков)."""
    repo = SnapshotRepository(session)
    for days_ago, value in pairs:
        await repo.add(
            account.id, subscribers=value, taken_at=NOW - timedelta(days=days_ago)
        )


# ── поводы для уведомлений ─────────────────────────────────────────
async def test_growth_spike_is_detected(
    session: AsyncSession, settings: Settings, account: ConnectedAccount
) -> None:
    await _snapshots(session, account, [(1, 10_000), (0, 12_000)])
    alert = await AlertService(session, settings).growth_alert(account, now=NOW)
    assert alert is not None
    assert alert.kind is NotificationKind.GROWTH_SPIKE
    assert alert.params["delta"] == 2_000
    assert alert.payload == {"from": 10_000, "to": 12_000, "percent": 20.0}


async def test_growth_drop_is_detected(
    session: AsyncSession, settings: Settings, account: ConnectedAccount
) -> None:
    await _snapshots(session, account, [(1, 10_000), (0, 8_500)])
    alert = await AlertService(session, settings).growth_alert(account, now=NOW)
    assert alert is not None
    assert alert.kind is NotificationKind.GROWTH_DROP
    assert alert.params["delta"] == -1_500


async def test_quiet_day_produces_no_alert(
    session: AsyncSession, settings: Settings, account: ConnectedAccount
) -> None:
    """Обычный рост не повод будить человека сообщением."""
    await _snapshots(session, account, [(1, 10_000), (0, 10_050)])
    assert await AlertService(session, settings).growth_alert(account, now=NOW) is None


async def test_tiny_channel_is_not_alerted(
    session: AsyncSession, settings: Settings, account: ConnectedAccount
) -> None:
    """У канала из десяти человек «+30 %» — это три подписчика."""
    await _snapshots(session, account, [(1, 10), (0, 13)])
    assert await AlertService(session, settings).growth_alert(account, now=NOW) is None


async def test_single_snapshot_gives_no_alert(
    session: AsyncSession, settings: Settings, account: ConnectedAccount
) -> None:
    """Сравнивать не с чем — молчим, а не считаем рост от нуля."""
    await _snapshots(session, account, [(0, 10_000)])
    assert await AlertService(session, settings).growth_alert(account, now=NOW) is None


async def test_rating_alert_fires_only_on_tier_change(
    session: AsyncSession, settings: Settings, account: ConnectedAccount
) -> None:
    ratings = RatingRepository(session)
    service = AlertService(session, settings)

    await ratings.add(
        scope=RatingScope.CHANNEL, subject_id=account.id, account_id=account.id,
        score=580, tier="advanced", data_quality=1.0, breakdown={},
    )
    await ratings.add(
        scope=RatingScope.CHANNEL, subject_id=account.id, account_id=account.id,
        score=595, tier="advanced", data_quality=1.0, breakdown={},
    )
    assert await service.rating_alert(account) is None, "шум внутри уровня — не повод"

    await ratings.add(
        scope=RatingScope.CHANNEL, subject_id=account.id, account_id=account.id,
        score=640, tier="pro", data_quality=1.0, breakdown={},
    )
    alert = await service.rating_alert(account)
    assert alert is not None
    assert alert.kind is NotificationKind.RATING_CHANGE
    assert alert.params["tier"] == "Pro"
    assert alert.params["was"] == "Advanced"


def test_subscription_alert_only_near_the_end(
    settings: Settings, user: User
) -> None:
    service = AlertService(None, settings)  # type: ignore[arg-type]
    far = Subscription(
        user_id=1, plan=Plan.PRO, status=SubscriptionStatus.ACTIVE,
        expires_at=NOW + timedelta(days=30),
    )
    soon = Subscription(
        user_id=1, plan=Plan.PRO, status=SubscriptionStatus.ACTIVE,
        expires_at=NOW + timedelta(hours=30),
    )
    assert service.subscription_alert(far, now=NOW) is None
    assert service.subscription_alert(None, now=NOW) is None
    alert = service.subscription_alert(soon, now=NOW)
    assert alert is not None
    assert alert.params["days"] == 2


# ── защита от спама ────────────────────────────────────────────────
async def test_same_alert_is_not_repeated_within_cooldown(
    session: AsyncSession, settings: Settings, account: ConnectedAccount, user: User
) -> None:
    await _snapshots(session, account, [(1, 10_000), (0, 12_000)])
    service = AlertService(session, settings)
    alert = await service.growth_alert(account, now=NOW)
    assert alert is not None

    assert await service.claim(user.id, alert) is not None
    assert await service.claim(user.id, alert) is None, "второе такое же — молча"

    stored = await NotificationRepository(session).recent_for_user(user.id)
    assert len(stored) == 1
    assert stored[0].kind is NotificationKind.GROWTH_SPIKE


async def test_different_channels_alert_independently(
    session: AsyncSession, settings: Settings, account: ConnectedAccount, user: User
) -> None:
    other = ConnectedAccount(
        user_id=user.id, platform=account.platform, external_id="-100999",
        title="Второй", bot_is_admin=True,
    )
    session.add(other)
    await session.flush()

    await _snapshots(session, account, [(1, 10_000), (0, 12_000)])
    await _snapshots(session, other, [(1, 5_000), (0, 6_500)])
    service = AlertService(session, settings)

    first = await service.growth_alert(account, now=NOW)
    second = await service.growth_alert(other, now=NOW)
    assert first and second
    assert await service.claim(user.id, first) is not None
    assert await service.claim(user.id, second) is not None, "другой канал — другое событие"


# ── выгрузка CSV ───────────────────────────────────────────────────
async def test_csv_export_has_rows_for_days_with_data(
    session: AsyncSession,
    settings: Settings,
    account: ConnectedAccount,
    fake_channel_provider,
) -> None:
    await _snapshots(session, account, [(2, 10_000), (1, 10_100), (0, 10_400)])
    service = ChannelService(session, fake_channel_provider, settings)
    report = await service.build_csv_report(account, days=30)

    assert [row.day.isoformat() for row in report.rows] == [
        "2026-12-14", "2026-12-15", "2026-12-16",
    ]
    assert [row.subscribers for row in report.rows] == [10_000, 10_100, 10_400]
    # Прирост первого дня неизвестен: предыдущего среза нет.
    assert [row.daily_change for row in report.rows] == [None, 100, 300]
    assert report.filename == "socialscore_demo_channel_2026-12-16.csv"


async def test_csv_export_is_readable_in_excel(
    session: AsyncSession,
    settings: Settings,
    account: ConnectedAccount,
    fake_channel_provider,
) -> None:
    await _snapshots(session, account, [(1, 10_000), (0, 10_100)])
    service = ChannelService(session, fake_channel_provider, settings)
    report = await service.build_csv_report(account, days=30)
    header = ["дата", "подписчики", "прирост за день", "публикаций", "реакций"]
    payload = build_channel_csv(report, header)

    text = payload.decode("utf-8")
    assert text.startswith(BOM), "без BOM Excel в Windows ломает кириллицу"
    assert text.splitlines()[0].lstrip(BOM) == f"sep={DELIMITER}"

    rows = list(csv.reader(io.StringIO(text.lstrip(BOM)), delimiter=DELIMITER))
    assert rows[1] == header
    assert rows[2][0] == "2026-12-15"
    # Колонки «просмотры» нет вовсе: её неоткуда взять.
    assert "просмотры" not in text.lower()


async def test_csv_export_is_empty_without_data(
    session: AsyncSession,
    settings: Settings,
    account: ConnectedAccount,
    fake_channel_provider,
) -> None:
    service = ChannelService(session, fake_channel_provider, settings)
    report = await service.build_csv_report(account, days=30)
    assert report.rows == []


async def test_csv_counts_posts_and_reactions(
    session: AsyncSession,
    settings: Settings,
    account: ConnectedAccount,
    fake_channel_provider,
) -> None:
    posts = PostRepository(session)
    for index in range(2):
        post = await posts.upsert(
            account.id,
            100 + index,
            published_at=NOW - timedelta(hours=1),
            text_preview="пост",
            content_type="text",
            has_media=False,
        )
        await posts.set_reactions(post, total=7, breakdown={"👍": 7})
    await _snapshots(session, account, [(0, 10_000)])

    report = await ChannelService(
        session, fake_channel_provider, settings
    ).build_csv_report(account, days=30)
    assert len(report.rows) == 1
    assert report.rows[0].posts == 2
    assert report.rows[0].reactions == 14


# ── ни одного обещания без кода ────────────────────────────────────
def test_every_plan_flag_is_enforced_in_code() -> None:
    """Флаг тарифа, который нигде не читают, — обещание без реализации.

    Так появились «экспорт отчёта» и «уведомления о резких изменениях»:
    в PlanLimits они были, в коде — нет, а карточка PRO их обещала.
    """
    package = pathlib.Path(__file__).resolve().parent.parent / "socialscore"
    sources = [
        path.read_text(encoding="utf-8")
        for path in package.rglob("*.py")
        if path.name != "plans.py"
    ]
    flags = [
        field.name
        for field in fields(PlanLimits)
        if field.type == "bool" or field.type is bool
    ]
    assert flags, "булевы флаги тарифа не нашлись"
    unused = [
        flag
        for flag in flags
        if not any(f"limits.{flag}" in source for source in sources)
    ]
    assert not unused, f"флаги тарифа ни на что не влияют: {unused}"


@pytest.mark.parametrize("plan", list(PLAN_LIMITS))
def test_free_plan_is_a_subset_of_pro(plan: Plan) -> None:
    free, pro = PLAN_LIMITS[Plan.FREE], PLAN_LIMITS[Plan.PRO]
    assert free.max_channels <= pro.max_channels
    assert free.history_days <= pro.history_days
    for field in fields(PlanLimits):
        if field.type == "bool" or field.type is bool:
            assert not (getattr(free, field.name) and not getattr(pro, field.name))


def test_locale_keys_cover_export_columns() -> None:
    from socialscore.locales.en import MESSAGES as EN
    from socialscore.locales.ru import MESSAGES as RU

    for key in (
        "export.col_date",
        "export.col_subscribers",
        "export.col_change",
        "export.col_posts",
        "export.col_reactions",
    ):
        assert key in RU and key in EN


def test_alert_texts_exist_for_every_kind() -> None:
    """У каждого повода должен быть текст, иначе пользователь получит ключ."""
    from socialscore.locales.en import MESSAGES as EN
    from socialscore.locales.ru import MESSAGES as RU

    expected = {
        NotificationKind.GROWTH_SPIKE: "alert.growth_spike",
        NotificationKind.GROWTH_DROP: "alert.growth_drop",
        NotificationKind.RATING_CHANGE: "alert.rating_up",
        NotificationKind.SUBSCRIPTION_EXPIRING: "alert.subscription_expiring",
        NotificationKind.ADMIN_RIGHTS_LOST: "channels.rights_lost",
    }
    assert set(expected) == set(NotificationKind), "появился повод без текста"
    for key in (*expected.values(), "alert.rating_down"):
        assert key in RU and key in EN


def test_alert_service_module_has_no_todo() -> None:
    """Страховка от заглушек: сервис обязан быть дописан."""
    source = (
        pathlib.Path(__file__).resolve().parent.parent
        / "socialscore/services/alert_service.py"
    ).read_text(encoding="utf-8")
    tree = ast.parse(source)
    bodies = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    ]
    assert bodies
    for node in bodies:
        statements = [s for s in node.body if not isinstance(s, ast.Expr)]
        assert statements, f"{node.name} — пустая заглушка"
