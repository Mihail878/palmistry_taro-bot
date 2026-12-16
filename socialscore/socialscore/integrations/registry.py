"""Реестр платформ.

Единая точка, где приложение узнаёт, какие платформы включены.
Меню строится по этому реестру — поэтому выключенная платформа
просто не превращается в неработающую кнопку.
"""

from __future__ import annotations

from dataclasses import dataclass

from aiogram import Bot

from socialscore.db.models.account import Platform
from socialscore.integrations.instagram import InstagramProvider
from socialscore.integrations.telegram import (
    TelegramChannelProvider,
    TelegramProfileProvider,
)


@dataclass(frozen=True, slots=True)
class PlatformIntegration:
    platform: Platform
    enabled: bool
    channels: object | None = None
    profiles: object | None = None


def build_registry(bot: Bot) -> dict[Platform, PlatformIntegration]:
    return {
        Platform.TELEGRAM: PlatformIntegration(
            platform=Platform.TELEGRAM,
            enabled=True,
            channels=TelegramChannelProvider(bot),
            profiles=TelegramProfileProvider(bot),
        ),
        Platform.INSTAGRAM: PlatformIntegration(
            platform=Platform.INSTAGRAM,
            enabled=False,
            channels=InstagramProvider(),
            profiles=None,
        ),
    }


def enabled_platforms(registry: dict[Platform, PlatformIntegration]) -> list[Platform]:
    return [p for p, integration in registry.items() if integration.enabled]
