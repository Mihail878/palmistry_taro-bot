"""Оформление чисел, дат и текста — без привязки к слою бота.

Модуль живёт в ``core``, потому что форматирование нужно не только
карточкам: уведомления собираются в сервисном слое, а выглядеть
должны так же, как всё остальное. Дублировать типографику ради
этого нельзя — расхождение в разделителях разрядов заметно сразу.

Русский текст требует запятой в дробях и неразрывных пробелов в
разрядах, английский — точки и запятой. Знак «плюс» ставится только
у изменений: вовлечённость «+1,25 %» читалась бы как рост, хотя это
уровень, а не прирост.
"""

from __future__ import annotations

import html
from datetime import datetime

NBSP = "\u00a0"
"""Неразрывный пробел — разряды чисел не должны переноситься."""

NNBSP = "\u202f"
"""Узкий неразрывный пробел — перед знаком процента."""

MINUS = "\u2212"
"""Настоящий минус, а не дефис: в тексте он заметно ровнее."""


def _minus(text: str) -> str:
    """Заменить дефис от ``format`` на настоящий минус.

    Иначе в одной строке уживаются «−340» от :func:`fmt_signed` и
    «-12,5 %» от :func:`fmt_percent`, и разнобой видно сразу.
    """
    return f"{MINUS}{text[1:]}" if text.startswith("-") else text


def _separators(locale: str) -> tuple[str, str, str]:
    """Разделители разрядов, дробной части и отбивка перед «%»."""
    if locale == "en":
        return ",", ".", ""
    return NBSP, ",", NNBSP


def fmt_int(value: float | None, locale: str = "ru") -> str:
    """Целое с разделителями разрядов: 18 420 / 18,420."""
    if value is None:
        return "—"
    thousands, _, _ = _separators(locale)
    return _minus(f"{round(value):,}".replace(",", thousands))


def fmt_float(value: float | None, digits: int = 2, locale: str = "ru") -> str:
    """Дробное без хвостовых нулей: 1,25 — но не 1,250 и не 1,2490."""
    if value is None:
        return "—"
    _, decimal, _ = _separators(locale)
    text = f"{value:,.{digits}f}"
    whole, _, fraction = text.partition(".")
    fraction = fraction.rstrip("0")
    thousands, _, _ = _separators(locale)
    whole = _minus(whole.replace(",", thousands))
    return f"{whole}{decimal}{fraction}" if fraction else whole


def fmt_percent(
    value: float | None,
    digits: int = 2,
    locale: str = "ru",
    *,
    signed: bool = False,
) -> str:
    """Проценты. ``signed`` — только для изменений, не для уровней."""
    if value is None:
        return "—"
    _, _, gap = _separators(locale)
    sign = "+" if signed and value > 0 else ""
    return f"{sign}{fmt_float(value, digits, locale)}{gap}%"


def fmt_signed(value: float | None, locale: str = "ru") -> str:
    """Изменение со знаком: +1 200, −340."""
    if value is None:
        return "—"
    if value < 0:
        return f"{MINUS}{fmt_int(abs(value), locale)}"
    sign = "+" if value > 0 else ""
    return f"{sign}{fmt_int(value, locale)}"


def fmt_date(moment: datetime | None, *, with_time: bool = False, locale: str = "ru") -> str:
    if moment is None:
        return "—"
    if locale == "en":
        return moment.strftime("%d %b %Y, %H:%M" if with_time else "%d %b %Y")
    return moment.strftime("%d.%m.%Y, %H:%M" if with_time else "%d.%m.%Y")


def esc(text: str | None) -> str:
    """Экранирование пользовательского текста для HTML-разметки Telegram.

    Без этого название канала вроде «Tom & Jerry» или «<Новости>»
    ломает разбор разметки, и Telegram отказывается отправлять
    сообщение целиком.
    """
    return html.escape(text, quote=False) if text else ""


def truncate(text: str | None, limit: int = 120) -> str:
    if not text:
        return ""
    clean = " ".join(text.split())
    return clean if len(clean) <= limit else clean[: limit - 1] + "…"
