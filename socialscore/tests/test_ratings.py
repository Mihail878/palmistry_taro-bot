"""Рейтинг: границы уровней и правило «нет данных — нет баллов»."""

from __future__ import annotations

from itertools import pairwise

import pytest

from socialscore.analytics import compute_engagement, compute_growth
from socialscore.integrations.base import (
    ChannelProfile,
    GiftSummary,
    ProfileAppearance,
    ProfileData,
)
from socialscore.ratings import score_channel, score_profile, tier_for
from socialscore.ratings.channel import ChannelRatingInput
from socialscore.ratings.engine import Component, score_components
from socialscore.ratings.profile import ProfileRatingInput
from socialscore.ratings.tiers import MAX_SCORE, TIERS


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (0, "beginner"),
        (199, "beginner"),
        (200, "amateur"),
        (399, "amateur"),
        (400, "advanced"),
        (599, "advanced"),
        (600, "pro"),
        (799, "pro"),
        (800, "elite"),
        (949, "elite"),
        (950, "legend"),
        (1000, "legend"),
    ],
)
def test_tier_boundaries(score: int, expected: str) -> None:
    assert tier_for(score).key == expected


def test_tiers_cover_full_range_without_gaps() -> None:
    assert TIERS[0].low == 0
    assert TIERS[-1].high == MAX_SCORE
    for previous, current in pairwise(TIERS):
        assert current.low == previous.high + 1


def test_tier_clamps_out_of_range_values() -> None:
    assert tier_for(-50).key == "beginner"
    assert tier_for(5000).key == "legend"


# ── правило «нет данных — нет баллов» ──────────────────────────────
def test_missing_component_adds_nothing() -> None:
    components = [
        Component("a", 50, lambda _: 1.0),
        Component("b", 50, lambda _: None),
    ]
    result = score_components(components, None)
    assert result.score == 500
    assert result.max_possible == 500
    assert result.data_quality == 0.5
    assert result.missing_keys() == ("b",)


def test_full_data_reaches_maximum() -> None:
    components = [Component("a", 50, lambda _: 1.0), Component("b", 50, lambda _: 1.0)]
    result = score_components(components, None)
    assert result.score == MAX_SCORE
    assert result.data_quality == 1.0
    assert not result.is_preliminary


def test_scores_are_clamped_to_unit_interval() -> None:
    result = score_components([Component("a", 100, lambda _: 7.5)], None)
    assert result.score == MAX_SCORE


def _channel_input(**overrides) -> ChannelRatingInput:
    profile = overrides.pop(
        "profile",
        ChannelProfile(
            external_id="-100123",
            title="Канал",
            username="channel",
            description="Описание канала длиной больше двадцати символов",
            subscribers=12_000,
            has_photo=True,
            max_reaction_count=11,
        ),
    )
    defaults = {
        "profile": profile,
        "growth_30d": compute_growth([], period_days=30),
        "engagement": compute_engagement(posts=0, reactions_total=0, subscribers=12_000),
        "posts_30d": 0,
        "active_days_30d": 0,
        "history_days": 0,
    }
    defaults.update(overrides)
    return ChannelRatingInput(**defaults)


def test_fresh_channel_is_preliminary() -> None:
    """Только что подключённый канал не может получить полный балл."""
    result = score_channel(_channel_input())
    assert result.is_preliminary
    assert result.max_possible < MAX_SCORE
    assert set(result.missing_keys()) == {"growth", "engagement", "consistency"}


def test_channel_without_subscribers_loses_audience_component() -> None:
    profile = ChannelProfile(
        external_id="-100123",
        title="Канал",
        username=None,
        description=None,
        subscribers=None,
    )
    result = score_channel(_channel_input(profile=profile))
    assert "audience" in result.missing_keys()


def test_presentation_rewards_complete_profile() -> None:
    bare = ChannelProfile(
        external_id="-100123",
        title="Канал",
        username=None,
        description=None,
        subscribers=1000,
    )
    rich = ChannelProfile(
        external_id="-100123",
        title="Канал",
        username="channel",
        description="Описание канала длиной больше двадцати символов",
        subscribers=1000,
        has_photo=True,
        max_reaction_count=11,
    )
    bare_score = score_channel(_channel_input(profile=bare)).score
    rich_score = score_channel(_channel_input(profile=rich)).score
    assert rich_score > bare_score


# ── профиль ────────────────────────────────────────────────────────
def _profile(**overrides) -> ProfileData:
    defaults = {
        "telegram_id": 1,
        "username": "tester",
        "first_name": "Тест",
        "last_name": None,
        "language_code": "ru",
        "is_premium": True,
        "appearance": ProfileAppearance(
            accent_color_id=5,
            profile_accent_color_id=3,
            emoji_status_custom_emoji_id="123",
            has_photo=True,
            bio="Описание",
            birthdate="11.03",
            has_personal_channel=True,
        ),
        "gifts": GiftSummary(
            total=12,
            unique_total=4,
            regular_total=8,
            star_value=400,
            rarest_name="Astral Shard",
            rarest_rarity_per_mille=2,
        ),
        "telegram_star_rating": 1200,
        "telegram_star_level": 12,
    }
    defaults.update(overrides)
    return ProfileData(**defaults)


def test_profile_without_gifts_loses_that_component() -> None:
    result = score_profile(ProfileRatingInput(_profile(gifts=None)))
    assert "gifts" in result.missing_keys()


def test_rare_gift_scores_above_common_one() -> None:
    rare = score_profile(ProfileRatingInput(_profile())).score
    common = score_profile(
        ProfileRatingInput(
            _profile(
                gifts=GiftSummary(
                    total=12,
                    unique_total=4,
                    regular_total=8,
                    star_value=400,
                    rarest_name="Common",
                    rarest_rarity_per_mille=280,
                )
            )
        )
    ).score
    assert rare > common


def test_empty_profile_scores_low_but_valid() -> None:
    result = score_profile(
        ProfileRatingInput(
            _profile(
                username=None,
                is_premium=False,
                appearance=ProfileAppearance(),
                gifts=GiftSummary(0, 0, 0, 0),
                telegram_star_rating=None,
                telegram_star_level=None,
            )
        )
    )
    assert 0 <= result.score <= MAX_SCORE
    assert result.score < 200


def test_breakdown_is_serialisable() -> None:
    import json

    result = score_profile(ProfileRatingInput(_profile()))
    assert json.loads(json.dumps(result.breakdown()))["score"] == result.score
