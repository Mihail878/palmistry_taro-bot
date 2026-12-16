"""Контракты интеграций и честность заглушек."""

from __future__ import annotations

import pytest
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties

from socialscore.core.errors import ProviderUnavailable
from socialscore.db.models.account import Platform
from socialscore.integrations.base import ChannelDataProvider, ProfileDataProvider
from socialscore.integrations.instagram import InstagramProvider
from socialscore.integrations.registry import build_registry, enabled_platforms
from socialscore.integrations.telegram import (
    TelegramChannelProvider,
    TelegramProfileProvider,
)
from socialscore.integrations.telegram.tdlib_provider import TdlibStatsProvider


@pytest.fixture
def bot() -> Bot:
    return Bot(token="123:TEST", default=DefaultBotProperties())


def test_telegram_providers_satisfy_the_protocols(bot: Bot) -> None:
    assert isinstance(TelegramChannelProvider(bot), ChannelDataProvider)
    assert isinstance(TelegramProfileProvider(bot), ProfileDataProvider)


def test_registry_enables_telegram_only(bot: Bot) -> None:
    """Instagram объявлен, но выключен — кнопки для него в меню нет."""
    registry = build_registry(bot)
    assert enabled_platforms(registry) == [Platform.TELEGRAM]
    assert registry[Platform.INSTAGRAM].enabled is False


async def test_instagram_provider_refuses_instead_of_faking() -> None:
    provider = InstagramProvider()
    assert provider.available is False
    for call in (
        provider.check_admin("1"),
        provider.fetch_profile("1"),
        provider.fetch_subscribers("1"),
    ):
        with pytest.raises(ProviderUnavailable) as exc:
            await call
        assert exc.value.reason_key == "note.instagram_next_stage"


async def test_tdlib_provider_declares_itself_unavailable() -> None:
    """Просмотры не подменяются числами: источник честно сообщает, что его нет."""
    provider = TdlibStatsProvider()
    assert provider.available is False

    with pytest.raises(ProviderUnavailable) as views:
        await provider.fetch_post_views(1, [1])
    assert views.value.reason_key == "note.views_unavailable"

    with pytest.raises(ProviderUnavailable) as forwards:
        await provider.fetch_post_forwards(1, [1])
    assert forwards.value.reason_key == "note.forwards_unavailable"


def test_capabilities_are_exposed_by_providers(bot: Bot) -> None:
    channel_caps = TelegramChannelProvider(bot).capabilities()
    profile_caps = TelegramProfileProvider(bot).capabilities()
    assert "subscribers" in channel_caps
    assert "gifts" in profile_caps
    assert channel_caps["views"].is_present is False
