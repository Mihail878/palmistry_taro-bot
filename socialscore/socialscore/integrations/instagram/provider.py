"""Instagram: подготовленное место под следующий этап.

На первом этапе Instagram намеренно не реализован — об этом сказано
в интерфейсе, кнопки-пустышки в меню нет. Архитектура уже готова:
достаточно реализовать протоколы из ``integrations.base`` и
зарегистрировать провайдер в ``integrations.registry``.

Как это будет работать (официальный путь, без обходов авторизации)
─────────────────────────────────────────────────────────────────
1. Instagram-аккаунт должен быть Professional (Business или Creator)
   и связан со страницей Facebook.
2. Приложение в Meta for Developers с продуктом
   «Instagram Graph API» и правами ``instagram_basic``,
   ``instagram_manage_insights``, ``pages_read_engagement``.
3. OAuth-редирект → short-lived token → обмен на long-lived token
   (60 дней) → периодическое обновление.
4. Токен хранится в ``connected_accounts.access_secret`` в
   зашифрованном виде (``core.security.SecretBox``).
5. Метрики: ``/{ig-user-id}?fields=followers_count,media_count``,
   ``/{ig-user-id}/insights?metric=reach,impressions``,
   ``/{media-id}/insights?metric=likes,comments,saved,shares,plays``.

Неофициальные способы (логин по паролю, парсинг приватных endpoint'ов)
в проекте не используются: это нарушает условия платформы и ломается
при первом же изменении на стороне Instagram.
"""

from __future__ import annotations

from socialscore.core.capabilities import Capability
from socialscore.core.errors import ProviderUnavailable
from socialscore.db.models.account import Platform

PROVIDER_NAME = "instagram"


class InstagramProvider:
    """Нереализованный провайдер. Честно сообщает об этом вместо выдумок."""

    platform = Platform.INSTAGRAM
    available = False

    async def check_admin(self, external_id: str) -> None:
        raise ProviderUnavailable(PROVIDER_NAME, "note.instagram_next_stage")

    async def fetch_profile(self, external_id: str) -> None:
        raise ProviderUnavailable(PROVIDER_NAME, "note.instagram_next_stage")

    async def fetch_subscribers(self, external_id: str) -> None:
        raise ProviderUnavailable(PROVIDER_NAME, "note.instagram_next_stage")

    def capabilities(self) -> dict[str, Capability]:
        return {}
