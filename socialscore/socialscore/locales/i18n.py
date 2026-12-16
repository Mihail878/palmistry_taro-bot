"""Простая локализация словарями.

Внешний gettext не нужен: ключей немного, а словарь в Python
проверяется тестом на полноту переводов.
"""

from __future__ import annotations

from socialscore.locales.en import MESSAGES as EN
from socialscore.locales.ru import MESSAGES as RU

SUPPORTED_LOCALES: tuple[str, ...] = ("ru", "en")
DEFAULT_LOCALE = "ru"

_CATALOGS: dict[str, dict[str, str]] = {"ru": RU, "en": EN}


def t(key: str, locale: str = DEFAULT_LOCALE, /, **kwargs: object) -> str:
    """Переводит ключ. Неизвестный ключ возвращается как есть — заметно в тестах."""
    catalog = _CATALOGS.get(locale) or _CATALOGS[DEFAULT_LOCALE]
    template = catalog.get(key) or _CATALOGS[DEFAULT_LOCALE].get(key) or key
    if not kwargs:
        return template
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError):  # pragma: no cover - защита от кривого шаблона
        return template


class Translator:
    """Переводчик с зафиксированной локалью — удобно прокидывать в хендлеры."""

    __slots__ = ("locale",)

    def __init__(self, locale: str = DEFAULT_LOCALE) -> None:
        self.locale = locale if locale in SUPPORTED_LOCALES else DEFAULT_LOCALE

    def __call__(self, key: str, **kwargs: object) -> str:
        return t(key, self.locale, **kwargs)

    def other_locale(self) -> str:
        return "en" if self.locale == "ru" else "ru"


def catalog(locale: str) -> dict[str, str]:
    return _CATALOGS.get(locale, _CATALOGS[DEFAULT_LOCALE])
