"""Сервисы: подключение канала, отчёт, сбор срезов, профиль."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.config import Settings
from socialscore.core.errors import (
    ChannelAccessError,
    ChannelAlreadyConnected,
    PlanLimitReached,
)
from socialscore.db.models import ConnectedAccount, Platform, User
from socialscore.db.repositories import (
    AccountRepository,
    PostRepository,
    SnapshotRepository,
)
from socialscore.integrations.base import (
    AdminCheck,
    GiftSummary,
    ProfileAppearance,
    ProfileData,
)
from socialscore.services import ChannelService, ProfileService, UserContext
from tests.conftest import FakeChannelProvider


def service(session: AsyncSession, provider, settings: Settings) -> ChannelService:
    return ChannelService(session, provider, settings)


# ── подключение ────────────────────────────────────────────────────
async def test_connect_creates_account_and_first_snapshot(
    session: AsyncSession, context: UserContext, settings: Settings
) -> None:
    provider = FakeChannelProvider()
    account = await service(session, provider, settings).connect(
        context, "@demo_channel"
    )

    assert account.external_id == "-1001234567890"
    assert account.bot_is_admin is True
    assert account.connected_at is not None

    snapshots = await SnapshotRepository(session).series(account.id, days=1)
    assert len(snapshots) == 1
    assert snapshots[0].subscribers == 12_000


async def test_connect_rejects_non_admin_bot(
    session: AsyncSession, context: UserContext, settings: Settings
) -> None:
    provider = FakeChannelProvider(
        admin=AdminCheck(is_admin=False, status="member")
    )
    with pytest.raises(ChannelAccessError) as exc:
        await service(session, provider, settings).connect(context, "@demo_channel")
    assert exc.value.reason_key == "error.not_admin"

    assert await AccountRepository(session).count_for_user(context.user.id) == 0


async def test_connect_twice_is_rejected(
    session: AsyncSession, context: UserContext, settings: Settings
) -> None:
    provider = FakeChannelProvider()
    channels = service(session, provider, settings)
    await channels.connect(context, "@demo_channel")

    refreshed = UserContext(
        user=context.user,
        plan=context.plan,
        limits=context.limits,
        channels_count=1,
    )
    with pytest.raises((ChannelAlreadyConnected, PlanLimitReached)):
        await channels.connect(refreshed, "@demo_channel")


async def test_free_plan_limit_is_enforced(
    session: AsyncSession, user: User, settings: Settings
) -> None:
    from socialscore.db.models import Plan
    from socialscore.payments.plans import limits_for

    context = UserContext(
        user=user,
        plan=Plan.FREE,
        limits=limits_for(Plan.FREE, settings),
        channels_count=1,
    )
    with pytest.raises(PlanLimitReached):
        await service(session, FakeChannelProvider(), settings).connect(
            context, "@another"
        )


async def test_disconnect_keeps_history(
    session: AsyncSession, context: UserContext, settings: Settings
) -> None:
    provider = FakeChannelProvider()
    channels = service(session, provider, settings)
    account = await channels.connect(context, "@demo_channel")

    await channels.disconnect(account)
    assert account.is_active is False
    assert await SnapshotRepository(session).count(account.id) == 1


# ── нормализация ввода ─────────────────────────────────────────────
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("@channel", "@channel"),
        ("channel", "@channel"),
        ("https://t.me/channel", "@channel"),
        ("t.me/channel/", "@channel"),
        ("https://t.me/channel?single", "@channel"),
        ("-1001234567890", "-1001234567890"),
    ],
)
def test_channel_input_normalisation(raw: str, expected: str) -> None:
    from socialscore.integrations.telegram import TelegramChannelProvider

    assert TelegramChannelProvider.normalize_input(raw) == expected


def test_private_invite_link_is_rejected_with_reason() -> None:
    from socialscore.integrations.telegram import TelegramChannelProvider

    with pytest.raises(ChannelAccessError) as exc:
        TelegramChannelProvider.normalize_input("https://t.me/+AbCdEf123")
    assert exc.value.reason_key == "error.private_invite_link"


# ── отчёт ──────────────────────────────────────────────────────────
async def test_report_on_fresh_channel_reports_missing_metrics(
    session: AsyncSession, context: UserContext, settings: Settings
) -> None:
    provider = FakeChannelProvider()
    channels = service(session, provider, settings)
    account = await channels.connect(context, "@demo_channel")

    report = await channels.build_report(account, context)

    assert report.profile.subscribers == 12_000
    assert not report.growth_30d.absolute.is_present
    assert not report.engagement.avg_reactions_per_post.is_present
    assert report.rating.is_preliminary


async def test_report_uses_collected_posts_and_reactions(
    session: AsyncSession, context: UserContext, settings: Settings
) -> None:
    provider = FakeChannelProvider()
    channels = service(session, provider, settings)
    account = await channels.connect(context, "@demo_channel")

    posts = PostRepository(session)
    for index in range(4):
        post = await posts.upsert(
            account.id,
            100 + index,
            published_at=datetime.now(UTC) - timedelta(days=index),
            text_preview=f"Пост {index}",
            content_type="text",
            has_media=False,
        )
        await posts.set_reactions(post, total=60, breakdown={"👍": 60})

    # Срез внутри окна истории бесплатного тарифа (7 дней),
    # иначе прирост честно останется недоступным.
    snapshots = SnapshotRepository(session)
    await snapshots.add(
        account.id,
        subscribers=11_000,
        taken_at=datetime.now(UTC) - timedelta(days=3),
    )

    report = await channels.build_report(account, context)

    assert report.posts_total == 4
    assert report.engagement.reactions_total == 240
    assert report.engagement.avg_reactions_per_post.value == 60.0
    assert report.growth_30d.absolute.is_present
    assert report.growth_30d.absolute.value == 1_000
    assert len(report.top_posts) == 4


async def test_verify_rights_marks_lost_access(
    session: AsyncSession, account: ConnectedAccount, settings: Settings
) -> None:
    provider = FakeChannelProvider(
        error=ChannelAccessError("error.bot_not_in_chat")
    )
    assert await service(session, provider, settings).verify_rights(account) is False
    assert account.bot_is_admin is False
    assert account.last_error == "error.bot_not_in_chat"


# ── профиль ────────────────────────────────────────────────────────
class FakeProfileProvider:
    platform = Platform.TELEGRAM

    def __init__(self, data: ProfileData) -> None:
        self._data = data

    async def fetch_profile(self, telegram_id: int, *, known_user=None) -> ProfileData:
        return self._data

    def capabilities(self) -> dict:
        from socialscore.core.capabilities import PROFILE_CAPABILITIES

        return PROFILE_CAPABILITIES


async def test_profile_analysis_saves_snapshot(
    session: AsyncSession, user: User
) -> None:
    data = ProfileData(
        telegram_id=user.telegram_id,
        username="tester",
        first_name="Тест",
        last_name=None,
        language_code="ru",
        is_premium=True,
        appearance=ProfileAppearance(has_photo=True, bio="Привет", accent_color_id=1),
        gifts=GiftSummary(
            total=3, unique_total=1, regular_total=2, star_value=100,
            rarest_name="Shard", rarest_rarity_per_mille=5,
        ),
        telegram_star_rating=500,
        telegram_star_level=5,
    )
    service_ = ProfileService(session, FakeProfileProvider(data))
    report = await service_.analyze(
        user.telegram_id, requested_by_user_id=user.id
    )

    assert report.snapshot.gifts_total == 3
    assert report.snapshot.unique_gifts_total == 1
    assert report.snapshot.telegram_star_rating == 500
    assert report.rating.score > 0

    latest = await service_.profiles.latest(user.telegram_id)
    assert latest is not None and latest.username == "tester"


async def test_profile_without_chat_access_marks_missing(
    session: AsyncSession, user: User
) -> None:
    data = ProfileData(
        telegram_id=999,
        username=None,
        first_name=None,
        last_name=None,
        language_code=None,
        is_premium=None,
        appearance=ProfileAppearance(),
        gifts=None,
        telegram_star_rating=None,
        telegram_star_level=None,
        missing=("bio", "appearance", "gifts", "telegram_rating"),
    )
    report = await ProfileService(session, FakeProfileProvider(data)).analyze(999)
    assert set(report.rating.missing_keys()) >= {"gifts", "telegram_rating"}
    assert report.rating.is_preliminary


async def test_free_plan_history_window_limits_growth(
    session: AsyncSession, context: UserContext, settings: Settings
) -> None:
    """На бесплатном тарифе срез старше окна истории в прирост не попадает."""
    channels = service(session, FakeChannelProvider(), settings)
    account = await channels.connect(context, "@demo_channel")
    await SnapshotRepository(session).add(
        account.id,
        subscribers=9_000,
        taken_at=datetime.now(UTC) - timedelta(days=20),
    )

    report = await channels.build_report(account, context)
    assert not report.growth_30d.absolute.is_present


async def test_pro_plan_sees_longer_history(
    session: AsyncSession, pro_context: UserContext, settings: Settings
) -> None:
    channels = service(session, FakeChannelProvider(), settings)
    account = await channels.connect(pro_context, "@demo_channel")
    await SnapshotRepository(session).add(
        account.id,
        subscribers=9_000,
        taken_at=datetime.now(UTC) - timedelta(days=20),
    )

    report = await channels.build_report(account, pro_context)
    assert report.growth_30d.absolute.value == 3_000


# ── «Мои данные»: реальные счётчики ────────────────────────────────
async def test_data_summary_counts_only_this_user(session, settings) -> None:
    """Счётчики в карточке «Мои данные» не должны захватывать чужие строки."""
    from datetime import UTC, datetime

    from socialscore.db.models import (
        ChannelSnapshot,
        ComparisonHistory,
        ConnectedAccount,
        Notification,
        NotificationKind,
        Platform,
        Rating,
        RatingScope,
        User,
    )
    from socialscore.services import UserService

    mine = User(telegram_id=111, username="mine")
    other = User(telegram_id=222, username="other")
    session.add_all([mine, other])
    await session.flush()

    my_channel = ConnectedAccount(
        user_id=mine.id, platform=Platform.TELEGRAM, external_id="-100111", title="Мой"
    )
    their_channel = ConnectedAccount(
        user_id=other.id, platform=Platform.TELEGRAM, external_id="-100222", title="Чужой"
    )
    session.add_all([my_channel, their_channel])
    await session.flush()

    now = datetime.now(UTC)
    session.add_all(
        [
            ChannelSnapshot(account_id=my_channel.id, taken_at=now, subscribers=10),
            ChannelSnapshot(account_id=their_channel.id, taken_at=now, subscribers=99),
            Rating(
                scope=RatingScope.CHANNEL,
                platform=Platform.TELEGRAM,
                subject_id=my_channel.id,
                account_id=my_channel.id,
                score=500,
                tier="advanced",
            ),
            Rating(
                scope=RatingScope.PROFILE,
                platform=Platform.TELEGRAM,
                subject_id=mine.telegram_id,
                score=300,
                tier="amateur",
            ),
            Rating(
                scope=RatingScope.CHANNEL,
                platform=Platform.TELEGRAM,
                subject_id=their_channel.id,
                account_id=their_channel.id,
                score=700,
                tier="pro",
            ),
            ComparisonHistory(
                user_id=mine.id, left_label="А", right_label="Б", result={}
            ),
            Notification(user_id=mine.id, kind=NotificationKind.GROWTH_SPIKE),
            Notification(user_id=other.id, kind=NotificationKind.GROWTH_DROP),
        ]
    )
    await session.flush()

    summary = await UserService(session, settings).data_summary(mine)
    assert summary.channels == 1
    assert summary.snapshots == 1
    assert summary.ratings == 2  # канал + собственный профиль, чужой не считается
    assert summary.comparisons == 1
    assert summary.notifications == 1
    assert summary.since is not None


async def test_data_summary_is_all_zeros_for_a_fresh_user(session, settings) -> None:
    from socialscore.db.models import User
    from socialscore.services import UserService

    fresh = User(telegram_id=333, username="fresh")
    session.add(fresh)
    await session.flush()

    summary = await UserService(session, settings).data_summary(fresh)
    assert (summary.channels, summary.snapshots, summary.posts) == (0, 0, 0)
    assert summary.last_notification_at is None
