"""Шифрование секретов, которые попадают в БД.

Пароли пользователей не хранятся и не запрашиваются — вообще.
Шифруются только машинные секреты (например, будущие OAuth-токены Instagram).
"""

from __future__ import annotations

import hashlib
import hmac

from cryptography.fernet import Fernet, InvalidToken

from socialscore.core.errors import ConfigurationError


class SecretBox:
    """Симметричное шифрование (Fernet, AES-128-CBC + HMAC-SHA256)."""

    def __init__(self, key: str) -> None:
        if not key:
            raise ConfigurationError(
                "SECRET_ENCRYPTION_KEY не задан. Сгенерируйте: "
                'python -c "from cryptography.fernet import Fernet; '
                'print(Fernet.generate_key().decode())"'
            )
        try:
            self._fernet = Fernet(key.encode() if isinstance(key, str) else key)
        except (ValueError, TypeError) as exc:  # pragma: no cover - защита от кривого ключа
            raise ConfigurationError(f"SECRET_ENCRYPTION_KEY некорректен: {exc}") from exc

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt(self, ciphertext: str) -> str:
        try:
            return self._fernet.decrypt(ciphertext.encode()).decode()
        except InvalidToken as exc:
            raise ConfigurationError(
                "Не удалось расшифровать секрет: ключ не совпадает с тем, "
                "которым данные были зашифрованы."
            ) from exc


def constant_time_equals(left: str, right: str) -> bool:
    """Сравнение без утечки по времени (для сверки webhook-секретов)."""
    return hmac.compare_digest(left.encode(), right.encode())


def webhook_secret_from_token(bot_token: str) -> str:
    """Детерминированный secret_token для webhook'а Telegram.

    Telegram допускает 1–256 символов из ``A-Za-z0-9_-``.
    """
    digest = hashlib.sha256(f"socialscore:{bot_token}".encode()).hexdigest()
    return digest[:48]
