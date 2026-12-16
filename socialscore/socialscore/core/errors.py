"""Доменные исключения приложения."""

from __future__ import annotations


class SocialScoreError(Exception):
    """Базовая ошибка приложения."""


class ConfigurationError(SocialScoreError):
    """Некорректная или неполная конфигурация."""


class ChannelAccessError(SocialScoreError):
    """Бот не может работать с каналом: нет прав, канал не найден, бот удалён."""

    def __init__(self, reason_key: str, *, detail: str | None = None) -> None:
        super().__init__(detail or reason_key)
        self.reason_key = reason_key
        self.detail = detail


class ChannelAlreadyConnected(SocialScoreError):
    """Канал уже привязан к этому пользователю."""


class PlanLimitReached(SocialScoreError):
    """Исчерпан лимит текущего тарифа."""

    def __init__(self, limit: int) -> None:
        super().__init__(f"plan limit reached: {limit}")
        self.limit = limit


class ProviderUnavailable(SocialScoreError):
    """Источник данных не подключён в этой сборке.

    Бросается намеренно: лучше явная ошибка, чем выдуманные цифры.
    """

    def __init__(self, provider: str, reason_key: str) -> None:
        super().__init__(f"{provider}: {reason_key}")
        self.provider = provider
        self.reason_key = reason_key


class NotEnoughData(SocialScoreError):
    """Истории недостаточно для расчёта метрики."""

    def __init__(self, metric: str, have: int, need: int) -> None:
        super().__init__(f"{metric}: {have}/{need} points")
        self.metric = metric
        self.have = have
        self.need = need
