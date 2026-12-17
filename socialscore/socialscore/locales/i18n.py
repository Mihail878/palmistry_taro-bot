"""Простая локализация словарями.

Внешний gettext не нужен: ключей немного, а словарь в Python
проверяется тестом на полноту переводов.
"""

from __future__ import annotations

from socialscore.core.logging import get_logger
from socialscore.locales.en import MESSAGES as EN
from socialscore.locales.ru import MESSAGES as RU

SUPPORTED_LOCALES: tuple[str, ...] = ("ru", "en")
DEFAULT_LOCALE = "ru"

_CATALOGS: dict[str, dict[str, str]] = {"ru": RU, "en": EN}

logger = get_logger(__name__)


def t(key: str, locale: str = DEFAULT_LOCALE, /, **kwargs: object) -> str:
    """Переводит ключ. Неизвестный ключ возвращается как есть — заметно в тестах."""
    catalog = _CATALOGS.get(locale) or _CATALOGS[DEFAULT_LOCALE]
    template = catalog.get(key) or _CATALOGS[DEFAULT_LOCALE].get(key) or key
    if not kwargs:
        return template
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError) as exc:
        # Лучше показать шаблон, чем уронить хендлер, но молчать нельзя:
        # пользователь увидит «{name}» вместо текста. Вызовы с литеральным
        # ключом проверяет test_every_message_call_fills_its_placeholders.
        logger.warning("i18n_format_failed", key=key, locale=locale, error=str(exc))
        return template


class Translator:
    """Переводчик с зафиксированной локалью — удобно прокидывать в хендлеры."""

    __slots__ = ("locale",)

    def __init__(self, locale: str = DEFAULT_LOCALE) -> None:
        self.locale = locale if locale in SUPPORTED_LOCALES else DEFAULT_LOCALE

    def __call__(self, key: str, **kwargs: object) -> str:
        return t(key, self.locale, **kwargs)

    def plural(self, key: str, count: int) -> str:
        """Форма слова по числу: «1 подписчик», «2 подписчика», «18 420 подписчиков».

        Формы хранятся в каталоге через вертикальную черту. Без этого
        русский текст сразу выдаёт машинный перевод.
        """
        forms = t(key, self.locale).split("|")
        if len(forms) < 3:
            forms = (forms + forms + forms)[:3]
        return forms[plural_index(count, self.locale)]

    def other_locale(self) -> str:
        return "en" if self.locale == "ru" else "ru"


def plural_index(count: int, locale: str) -> int:
    """0 — единственное, 1 — «два-четыре», 2 — множественное."""
    if locale != "ru":
        return 0 if abs(count) == 1 else 1
    tail = abs(int(count)) % 100
    if 11 <= tail <= 14:
        return 2
    tail %= 10
    if tail == 1:
        return 0
    if 2 <= tail <= 4:
        return 1
    return 2


def catalog(locale: str) -> dict[str, str]:
    return _CATALOGS.get(locale, _CATALOGS[DEFAULT_LOCALE])
