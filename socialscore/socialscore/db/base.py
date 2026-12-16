"""Декларативная база SQLAlchemy и общие типы."""

from __future__ import annotations

from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

# JSONB на PostgreSQL, обычный JSON на SQLite (тесты).
JSONType = sa.JSON().with_variant(postgresql.JSONB, "postgresql")

# Telegram id не влезают в INTEGER.
BigInt = sa.BigInteger().with_variant(sa.Integer, "sqlite")

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class UtcDateTime(TypeDecorator):
    """Время всегда timezone-aware в UTC, на любом диалекте.

    PostgreSQL возвращает aware-datetime, SQLite — наивный: часовой пояс
    он не хранит. Без этого типа один и тот же код сравнивал бы
    наивное время с aware и падал на SQLite.
    """

    impl = sa.DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("В базу допускается только timezone-aware datetime")
        return value.astimezone(UTC)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


def pg_enum(enum_cls, name: str) -> sa.Enum:
    """ENUM с значениями из ``value``, а не из имён членов.

    По умолчанию SQLAlchemy пишет в базу ИМЕНА членов (``TELEGRAM``).
    Нам нужны значения (``telegram``) — так читаемее в SQL и совпадает
    с тем, что видит остальной код.
    """
    return sa.Enum(
        enum_cls, name=name, values_callable=lambda cls: [m.value for m in cls]
    )


def utcnow() -> datetime:
    """Везде в проекте время — timezone-aware UTC."""
    return datetime.now(UTC)


class Base(DeclarativeBase):
    metadata = sa.MetaData(naming_convention=NAMING_CONVENTION)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), default=utcnow, server_default=sa.func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        server_default=sa.func.now(),
        nullable=False,
    )
