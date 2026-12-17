"""Конфигурация приложения. Единственный источник правды — переменные окружения."""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class PaymentsProvider(StrEnum):
    """Платёжный бэкенд. ``disabled`` — архитектура готова, приём денег выключен."""

    DISABLED = "disabled"
    TELEGRAM_STARS = "telegram_stars"
    PROVIDER_TOKEN = "provider_token"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ── Telegram ──────────────────────────────────────────────
    bot_token: SecretStr = Field(..., description="Токен бота от @BotFather")
    bot_admin_ids: Annotated[list[int], NoDecode] = Field(default_factory=list)
    default_locale: Literal["ru", "en"] = "ru"

    # ── PostgreSQL ────────────────────────────────────────────
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "socialscore"
    postgres_user: str = "socialscore"
    postgres_password: SecretStr = SecretStr("")
    database_url: str | None = None

    # ── Redis ─────────────────────────────────────────────────
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_url: str | None = None

    # ── Режим webhook (по умолчанию выключен, работает long polling) ──
    webhook_url: str = ""
    """Публичный https-адрес сервера, например ``https://bot.example.com``.

    Пусто — бот сам опрашивает Telegram (long polling); так проще и не нужен
    домен с сертификатом. Непусто — Telegram сам стучится в наш endpoint.
    """
    webhook_path: str = "/telegram/webhook"
    # Слушаем все интерфейсы: внутри контейнера иначе не достучаться снаружи,
    # а наружу порт публикует reverse proxy, а не сам uvicorn.
    web_host: str = "0.0.0.0"
    web_port: Annotated[int, Field(ge=1, le=65535)] = 8080

    # ── Безопасность ──────────────────────────────────────────
    secret_encryption_key: SecretStr = SecretStr("")

    rate_limit_messages: Annotated[int, Field(ge=1)] = 20
    rate_limit_window_seconds: Annotated[int, Field(ge=1)] = 60

    # ── Сбор статистики ───────────────────────────────────────
    snapshot_interval_minutes: Annotated[int, Field(ge=5)] = 60
    snapshot_retention_days: Annotated[int, Field(ge=0)] = 400

    # ── Уведомления о резких изменениях (PRO) ─────────────────
    alert_growth_percent: Annotated[float, Field(ge=1.0)] = 10.0
    """Порог суточного изменения подписчиков, при котором бот пишет владельцу."""
    alert_min_subscribers: Annotated[int, Field(ge=0)] = 50
    """Ниже этого размера процент скачет от пары человек — не тревожим."""
    alert_cooldown_hours: Annotated[int, Field(ge=1)] = 24
    alert_subscription_days: Annotated[int, Field(ge=1)] = 3

    # ── Тарифы ────────────────────────────────────────────────
    free_max_channels: Annotated[int, Field(ge=1)] = 1
    pro_max_channels: Annotated[int, Field(ge=1)] = 10
    free_history_days: Annotated[int, Field(ge=1)] = 7
    pro_history_days: Annotated[int, Field(ge=1)] = 365
    payments_provider: PaymentsProvider = PaymentsProvider.DISABLED
    payments_provider_token: SecretStr = SecretStr("")
    pro_price_stars: Annotated[int, Field(ge=1)] = 499

    # ── Логирование ───────────────────────────────────────────
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_json: bool = False

    @field_validator("bot_admin_ids", mode="before")
    @classmethod
    def _split_admin_ids(cls, value: object) -> object:
        """Принимает ``1,2,3`` из .env так же, как список из кода."""
        if isinstance(value, str):
            return [int(part) for part in value.replace(" ", "").split(",") if part]
        return value

    @field_validator("webhook_url")
    @classmethod
    def _check_webhook_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        if value and not value.startswith("https://"):
            raise ValueError(
                "WEBHOOK_URL должен начинаться с https:// — Telegram не принимает "
                "webhook по http. Оставьте пусто, чтобы работать через long polling."
            )
        return value

    @field_validator("webhook_path")
    @classmethod
    def _check_webhook_path(cls, value: str) -> str:
        value = value.strip()
        if not value.startswith("/"):
            raise ValueError("WEBHOOK_PATH должен начинаться со слэша, например /telegram/webhook")
        return value.rstrip("/") or "/"

    @model_validator(mode="after")
    def _check_payment_token(self) -> Settings:
        if (
            self.payments_provider is PaymentsProvider.PROVIDER_TOKEN
            and not self.payments_provider_token.get_secret_value()
        ):
            raise ValueError(
                "PAYMENTS_PROVIDER=provider_token требует непустой PAYMENTS_PROVIDER_TOKEN"
            )
        return self

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        password = self.postgres_password.get_secret_value()
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def alembic_url(self) -> str:
        """Alembic ходит синхронным драйвером."""
        return self.sqlalchemy_url.replace("+asyncpg", "+psycopg2").replace(
            "+aiosqlite", ""
        )

    @property
    def redis_dsn(self) -> str:
        if self.redis_url:
            return self.redis_url
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @property
    def webhook_enabled(self) -> bool:
        return bool(self.webhook_url)

    @property
    def webhook_endpoint(self) -> str:
        """Полный адрес, который получит Telegram в ``setWebhook``."""
        return f"{self.webhook_url}{self.webhook_path}"

    @property
    def payments_enabled(self) -> bool:
        return self.payments_provider is not PaymentsProvider.DISABLED


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Кэшированные настройки процесса."""
    return Settings()  # type: ignore[call-arg]
