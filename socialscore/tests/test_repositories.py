"""Слой репозиториев на реальной схеме."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.db.models import (
    ConnectedAccount,
    Plan,
    Platform,
    PostMetric,
    RatingScope,
    User,
)
from socialscore.db.repositories import (
    AccountRepository,
    ComparisonRepository,
    PostRepository,
    RatingRepository,
    SnapshotRepository,
    SubscriptionRepository,
    UserRepository,
)


async def test_user_get_or_create_is_idempotent(session: AsyncSession) -> None:
    repo = UserRepository(session)
    first, created_first = await repo.get_or_create(42, username="a", first_name="A")
    second, created_second = await repo.get_or_create(42, username="b", first_name="B")

    assert created_first is True
    assert created_second is False
    assert first.id == second.id
    assert second.username == "b"  # профиль обновляется при каждом заходе


async def test_user_display_name_prefers_username(session: AsyncSession) -> None:
    repo = UserRepository(session)
    named, _ = await repo.get_or_create(1, username="tester")
    anonymous, _ = await repo.get_or_create(2, first_name="Иван", last_name="Петров")
    bare, _ = await repo.get_or_create(3)

    assert named.display_name == "@tester"
    assert anonymous.display_name == "Иван Петров"
    assert bare.display_name == "id3"


async def test_account_scoping_blocks_foreign_access(
    session: AsyncSession, user: User, account: ConnectedAccount
) -> None:
    """Чужой account_id из callback_data не должен открывать канал."""
    other = User(telegram_id=999, locale="ru")
    session.add(other)
    await session.flush()

    repo = AccountRepository(session)
    assert await repo.get_owned(account.id, user.id) is not None
    assert await repo.get_owned(account.id, other.id) is None


async def test_find_any_by_external_returns_all_subscribers_of_a_channel(
    session: AsyncSession, user: User, account: ConnectedAccount
) -> None:
    """Один канал могут подключить несколько пользователей."""
    other = User(telegram_id=999, locale="ru")
    session.add(other)
    await session.flush()
    session.add(
        ConnectedAccount(
            user_id=other.id,
            platform=Platform.TELEGRAM,
            external_id=account.external_id,
            bot_is_admin=True,
        )
    )
    await session.flush()

    found = await AccountRepository(session).find_any_by_external(account.external_id)
    assert len(found) == 2


async def test_snapshot_series_is_ordered_and_windowed(
    session: AsyncSession, account: ConnectedAccount
) -> None:
    repo = SnapshotRepository(session)
    now = datetime.now(UTC)
    for days_ago, value in ((40, 100), (20, 200), (1, 300)):
        await repo.add(
            account.id, subscribers=value, taken_at=now - timedelta(days=days_ago)
        )

    month = await repo.series(account.id, days=30)
    assert [s.subscribers for s in month] == [200, 300]

    latest = await repo.latest(account.id)
    assert latest is not None and latest.subscribers == 300


async def test_snapshot_purge_respects_retention(
    session: AsyncSession, account: ConnectedAccount
) -> None:
    repo = SnapshotRepository(session)
    now = datetime.now(UTC)
    await repo.add(account.id, subscribers=1, taken_at=now - timedelta(days=500))
    await repo.add(account.id, subscribers=2, taken_at=now)

    assert await repo.purge_older_than(0) == 0  # 0 = не чистить
    assert await repo.purge_older_than(400) == 1
    assert await repo.count(account.id) == 1


async def test_post_upsert_does_not_duplicate(
    session: AsyncSession, account: ConnectedAccount
) -> None:
    repo = PostRepository(session)
    now = datetime.now(UTC)
    await repo.upsert(
        account.id, 10, published_at=now, text_preview="первый",
        content_type="text", has_media=False,
    )
    await repo.upsert(
        account.id, 10, published_at=now, text_preview="исправленный",
        content_type="text", has_media=False,
    )

    assert await repo.count(account.id) == 1
    post = await repo.get_by_message(account.id, 10)
    assert post is not None and post.text_preview == "исправленный"


async def test_post_reactions_keep_history(
    session: AsyncSession, account: ConnectedAccount
) -> None:
    repo = PostRepository(session)
    post = await repo.upsert(
        account.id, 11, published_at=datetime.now(UTC), text_preview=None,
        content_type="text", has_media=False,
    )
    await repo.set_reactions(post, total=5, breakdown={"👍": 5})
    await repo.set_reactions(post, total=9, breakdown={"👍": 5, "🔥": 4})

    assert post.reactions_total == 9
    assert post.reactions_breakdown == {"👍": 5, "🔥": 4}

    # История измерений: связь ленивая, поэтому читаем её запросом,
    # а не обращением к атрибуту (в async-сессии это запрещено).
    measured = await session.scalars(
        sa.select(PostMetric).where(PostMetric.post_id == post.id)
    )
    assert [m.reactions_total for m in measured] == [5, 9]


async def test_top_posts_are_sorted_by_reactions(
    session: AsyncSession, account: ConnectedAccount
) -> None:
    repo = PostRepository(session)
    for message_id, reactions in ((1, 3), (2, 50), (3, 10)):
        post = await repo.upsert(
            account.id, message_id, published_at=datetime.now(UTC),
            text_preview=None, content_type="text", has_media=False,
        )
        await repo.set_reactions(post, total=reactions, breakdown={"👍": reactions})

    top = await repo.top_by_reactions(account.id, limit=2)
    assert [p.message_id for p in top] == [2, 3]


async def test_subscription_expires_automatically(
    session: AsyncSession, user: User
) -> None:
    repo = SubscriptionRepository(session)
    await repo.grant(
        user.id, plan=Plan.PRO, expires_at=datetime.now(UTC) - timedelta(days=1)
    )

    assert await repo.active_for_user(user.id) is None
    assert await repo.current_plan(user.id) is Plan.FREE


async def test_active_subscription_grants_pro(
    session: AsyncSession, user: User
) -> None:
    repo = SubscriptionRepository(session)
    await repo.grant(
        user.id, plan=Plan.PRO, expires_at=datetime.now(UTC) + timedelta(days=30)
    )
    assert await repo.current_plan(user.id) is Plan.PRO


async def test_rating_history_is_chronological(
    session: AsyncSession, account: ConnectedAccount
) -> None:
    repo = RatingRepository(session)
    for score in (100, 200, 300):
        await repo.add(
            scope=RatingScope.CHANNEL,
            subject_id=account.id,
            score=score,
            tier="beginner",
            data_quality=0.5,
            breakdown={},
            account_id=account.id,
        )

    history = await repo.history(RatingScope.CHANNEL, account.id)
    assert [r.score for r in history] == [100, 200, 300]

    latest = await repo.latest(RatingScope.CHANNEL, account.id)
    assert latest is not None and latest.score == 300


async def test_comparison_history_is_saved(
    session: AsyncSession, user: User, account: ConnectedAccount
) -> None:
    repo = ComparisonRepository(session)
    await repo.add(
        user_id=user.id,
        left_account_id=account.id,
        right_account_id=None,
        left_label="@a",
        right_label="@b",
        winner_account_id=account.id,
        result={"rows": []},
    )
    recent = await repo.recent(user.id)
    assert len(recent) == 1 and recent[0].left_label == "@a"


async def test_deleting_user_cascades(session: AsyncSession, user: User, account: ConnectedAccount) -> None:
    await SnapshotRepository(session).add(account.id, subscribers=10)
    await session.delete(user)
    await session.flush()

    assert await AccountRepository(session).count_for_user(user.id) == 0
