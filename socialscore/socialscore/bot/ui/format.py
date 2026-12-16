"""Форматирование значений для сообщений.

Ключевая функция — ``fmt_measurement``: она не умеет печатать ноль
вместо отсутствующих данных, потому что на вход получает Measurement.
"""

from __future__ import annotations

import html
from datetime import datetime

from socialscore.analytics.measurement import Measurement
from socialscore.locales import Translator

NBSP = "\u00a0"


def fmt_int(value: float | None, locale: str = "ru") -> str:
    """Разряды неразрывным пробелом: 12 345."""
    if value is None:
        return "—"
    return f"{int(value):,}".replace(",", NBSP)


def fmt_float(value: float | None, digits: int = 2) -> str:
    if value is None:
        return "—"
    text = f"{value:.{digits}f}".rstrip("0").rstrip(".")
    return text or "0"


def fmt_percent(value: float | None, digits: int = 2) -> str:
    if value is None:
        return "—"
    sign = "+" if value > 0 else ""
    return f"{sign}{fmt_float(value, digits)}%"


def fmt_signed(value: float | None, locale: str = "ru") -> str:
    if value is None:
        return "—"
    sign = "+" if value > 0 else ""
    return f"{sign}{fmt_int(value, locale)}"


def fmt_measurement(
    measurement: Measurement,
    tr: Translator,
    *,
    kind: str = "int",
    digits: int = 2,
) -> str:
    """Значение либо честная пометка «нет данных».

    Оформление задаётся здесь, а не в шаблоне: иначе отсутствующее
    значение пришлось бы оборачивать в <b>, и «нет данных» выглядело
    бы так же весомо, как настоящая цифра.
    """
    if not measurement.is_present:
        return absent_marker(tr)
    if kind == "percent":
        value = fmt_percent(float(measurement.value), digits)
    elif kind == "float":
        value = fmt_float(float(measurement.value), digits)
    elif kind == "signed":
        value = fmt_signed(measurement.value)
    else:
        value = fmt_int(measurement.value)
    return f"<b>{value}</b>"


def absent_marker(tr: Translator) -> str:
    """Единый вид отсутствующих данных во всех карточках."""
    return f"<i>{tr('common.no_data')}</i>"


def present(value: str) -> str:
    return f"<b>{value}</b>"


def fmt_date(moment: datetime | None, *, with_time: bool = False) -> str:
    if moment is None:
        return "—"
    return moment.strftime("%d.%m.%Y %H:%M" if with_time else "%d.%m.%Y")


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
