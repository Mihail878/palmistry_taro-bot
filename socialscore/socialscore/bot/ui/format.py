"""Форматирование значений для сообщений.

Две вещи, ради которых файл существует.

Первая — ``fmt_measurement``: она физически не умеет напечатать ноль
вместо отсутствующих данных, потому что на вход получает Measurement.

Вторая — типографика. Русский текст требует запятой в дробях и
неразрывных пробелов в разрядах, английский — точки и запятой.
Знак «плюс» ставится только у изменений: вовлечённость «+1,25 %»
читалась бы как рост, хотя это уровень, а не прирост.
"""

from __future__ import annotations

import html
from collections.abc import Sequence
from datetime import datetime

from socialscore.analytics.measurement import Measurement
from socialscore.locales import Translator

NBSP = "\u00a0"
"""Неразрывный пробел — разряды чисел не должны переноситься."""

NNBSP = "\u202f"
"""Узкий неразрывный пробел — перед знаком процента."""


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
    return f"{round(value):,}".replace(",", thousands)


def fmt_float(value: float | None, digits: int = 2, locale: str = "ru") -> str:
    """Дробное без хвостовых нулей: 1,25 — но не 1,250 и не 1,2490."""
    if value is None:
        return "—"
    _, decimal, _ = _separators(locale)
    text = f"{value:,.{digits}f}"
    whole, _, fraction = text.partition(".")
    fraction = fraction.rstrip("0")
    thousands, _, _ = _separators(locale)
    whole = whole.replace(",", thousands)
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
        # Настоящий минус, а не дефис: в тексте он заметно ровнее.
        return f"\u2212{fmt_int(abs(value), locale)}"
    sign = "+" if value > 0 else ""
    return f"{sign}{fmt_int(value, locale)}"


def fmt_measurement(
    measurement: Measurement,
    tr: Translator,
    *,
    kind: str = "int",
    digits: int = 2,
    signed: bool = False,
) -> str:
    """Значение либо честная пометка «нет данных».

    Оформление задаётся здесь, а не в шаблоне: иначе отсутствующее
    значение пришлось бы оборачивать в <b>, и «нет данных» выглядело
    бы так же весомо, как настоящая цифра.
    """
    if not measurement.is_present:
        return absent_marker(tr)
    locale = tr.locale
    if kind == "percent":
        value = fmt_percent(float(measurement.value), digits, locale, signed=signed)
    elif kind == "float":
        value = fmt_float(float(measurement.value), digits, locale)
    elif kind == "signed":
        value = fmt_signed(measurement.value, locale)
    else:
        value = fmt_int(measurement.value, locale)
    return f"<b>{value}</b>"


def absent_marker(tr: Translator) -> str:
    """Единый вид отсутствующих данных во всех карточках."""
    return f"<i>{tr('common.no_data')}</i>"


def present(value: str) -> str:
    return f"<b>{value}</b>"


def fmt_date(moment: datetime | None, *, with_time: bool = False, locale: str = "ru") -> str:
    if moment is None:
        return "—"
    if locale == "en":
        return moment.strftime("%d %b %Y, %H:%M" if with_time else "%d %b %Y")
    return moment.strftime("%d.%m.%Y, %H:%M" if with_time else "%d.%m.%Y")


def fmt_bool(value: bool | None, tr: Translator) -> str:
    if value is None:
        return tr("common.unknown")
    return tr("common.yes") if value else tr("common.no")


def esc(text: str | None) -> str:
    """Экранирование пользовательского текста для HTML-разметки Telegram."""
    return html.escape(text, quote=False) if text else ""


def truncate(text: str | None, limit: int = 120) -> str:
    if not text:
        return ""
    clean = " ".join(text.split())
    return clean if len(clean) <= limit else clean[: limit - 1] + "…"


def mono_table(rows: Sequence[Sequence[str]], *, align: str) -> str:
    """Моноширинная таблица в <pre>: колонки выравниваются по ширине.

    Telegram не разрешает разметку внутри <pre>, поэтому в таблицу
    попадают только числа и подписи — ни тегов, ни эмодзи, которые
    всё равно сбили бы выравнивание.
    """
    if not rows:
        return ""
    width = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    lines = []
    for row in rows:
        cells = [
            cell.rjust(width[i]) if align[i] == "r" else cell.ljust(width[i])
            for i, cell in enumerate(row)
        ]
        lines.append("  ".join(cells).rstrip())
    body = "\n".join(esc(line) for line in lines)
    return f"<pre>{body}</pre>"
