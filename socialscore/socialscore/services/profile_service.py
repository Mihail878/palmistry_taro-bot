"""Анализ личного профиля Telegram."""

from __future__ import annotations

from dataclasses import dataclass

from aiogram.types import User as TgUser
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.core.logging import get_logger
from socialscore.db.models import ProfileSnapshot, RatingScope
from socialscore.db.repositories import ProfileRepository, RatingRepository
from socialscore.integrations.base import ProfileData
from socialscore.integrations.telegram import TelegramProfileProvider
from socialscore.ratings.engine import RatingResult
from socialscore.ratings.profile import ProfileRatingInput, score_profile

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ProfileReport:
    data: ProfileData
    rating: RatingResult
    snapshot: ProfileSnapshot


class ProfileService:
    def __init__(self, session: AsyncSession, provider: TelegramProfileProvider) -> None:
        self._session = session
        self._provider = provider
        self.profiles = ProfileRepository(session)
        self.ratings = RatingRepository(session)

    async def analyze(
        self,
        telegram_id: int,
        *,
        known_user: TgUser | None = None,
        requested_by_user_id: int | None = None,
    ) -> ProfileReport:
        data = await self._provider.fetch_profile(telegram_id, known_user=known_user)
        rating = score_profile(ProfileRatingInput(profile=data))

        snapshot = ProfileSnapshot(
            telegram_id=telegram_id,
            requested_by_user_id=requested_by_user_id,
            username=data.username,
            display_name=" ".join(
                part for part in (data.first_name, data.last_name) if part
            )
            or None,
            is_premium=data.is_premium,
            has_bio=bool(data.appearance.bio),
            gifts_total=data.gifts.total if data.gifts else None,
            unique_gifts_total=data.gifts.unique_total if data.gifts else None,
            telegram_star_rating=data.telegram_star_rating,
            appearance={
                "accent_color_id": data.appearance.accent_color_id,
                "profile_accent_color_id": data.appearance.profile_accent_color_id,
                "emoji_status": data.appearance.emoji_status_custom_emoji_id,
                "profile_background": data.appearance.profile_background_custom_emoji_id,
                "has_photo": data.appearance.has_photo,
                "has_personal_channel": data.appearance.has_personal_channel,
                "birthdate": data.appearance.birthdate,
            },
            gifts={"items": list(data.gifts.items)} if data.gifts else None,
            raw={"missing": list(data.missing)},
        )
        await self.profiles.add(snapshot)
        await self.ratings.add(
            scope=RatingScope.PROFILE,
            subject_id=telegram_id,
            score=rating.score,
            tier=rating.tier.key,
            data_quality=rating.data_quality,
            breakdown=rating.breakdown(),
        )
        logger.info(
            "profile_analyzed",
            telegram_id=telegram_id,
            score=rating.score,
            missing=data.missing,
        )
        return ProfileReport(data=data, rating=rating, snapshot=snapshot)
