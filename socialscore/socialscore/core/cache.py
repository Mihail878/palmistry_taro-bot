"""Redis: кэш и счётчики анти-флуда.

Redis — не обязательная зависимость для запуска: если он недоступен,
приложение работает с in-memory заглушкой и пишет предупреждение.
Так локальный запуск не ломается, а прод получает нормальный кэш.
"""

from __future__ import annotations

import time
from typing import Protocol

from socialscore.core.logging import get_logger

logger = get_logger(__name__)


class RateLimiter(Protocol):
    async def hit(self, key: str, *, limit: int, window_seconds: int) -> bool:
        """Возвращает True, если запрос разрешён."""
        ...


class RedisRateLimiter:
    """Скользящее окно на Redis (INCR + EXPIRE)."""

    def __init__(self, client: object) -> None:
        self._client = client

    async def hit(self, key: str, *, limit: int, window_seconds: int) -> bool:
        redis_key = f"ratelimit:{key}:{int(time.time()) // window_seconds}"
        pipe = self._client.pipeline()  # type: ignore[attr-defined]
        pipe.incr(redis_key)
        pipe.expire(redis_key, window_seconds)
        count, _ = await pipe.execute()
        return int(count) <= limit


class MemoryRateLimiter:
    """Фолбэк без Redis. Подходит для одного процесса и тестов."""

    def __init__(self) -> None:
        self._buckets: dict[str, tuple[int, int]] = {}

    async def hit(self, key: str, *, limit: int, window_seconds: int) -> bool:
        bucket = int(time.time()) // window_seconds
        current_bucket, count = self._buckets.get(key, (bucket, 0))
        if current_bucket != bucket:
            current_bucket, count = bucket, 0
        count += 1
        self._buckets[key] = (current_bucket, count)
        return count <= limit


async def build_rate_limiter(redis_dsn: str) -> RateLimiter:
    """Пытается поднять Redis, иначе честно откатывается в память."""
    try:
        from redis.asyncio import Redis

        client = Redis.from_url(redis_dsn, decode_responses=True)
        await client.ping()
    except Exception as exc:  # noqa: BLE001 - любая проблема => фолбэк
        logger.warning("redis_unavailable", dsn=redis_dsn, error=str(exc))
        return MemoryRateLimiter()
    logger.info("redis_connected", dsn=redis_dsn)
    return RedisRateLimiter(client)
