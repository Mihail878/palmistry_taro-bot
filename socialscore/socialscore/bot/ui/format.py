"""Форматирование значений для сообщений бота.

Типографика чисел и дат вынесена в :mod:`socialscore.core.format`:
ею пользуются и карточки, и уведомления, которые собираются вне
слоя бота. Здесь остаётся то, что знает про Translator и про
Measurement, — то есть про честность вывода.

Главная из таких вещей — ``fmt_measurement``: она физически не умеет
напечатать ноль вместо отсутствующих данных, потому что на вход
получает Measurement, а не число.
"""

from __future__ import annotations

from collections.abc import Sequence

from socialscore.analytics.measurement import Measurement
from socialscore.core.format import (
    MINUS,
    NBSP,
    NNBSP,
    esc,
    fmt_date,
    fmt_float,
    fmt_int,
    fmt_percent,
    fmt_signed,
    truncate,
)
from socialscore.locales import Translator

__all__ = [
    "MINUS",
    "NBSP",
    "NNBSP",
    "absent_marker",
    "esc",
    "fmt_bool",
    "fmt_date",
    "fmt_float",
    "fmt_int",
    "fmt_measurement",
    "fmt_percent",
    "fmt_signed",
    "mono_table",
    "present",
    "truncate",
]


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


def fmt_bool(value: bool | None, tr: Translator) -> str:
    if value is None:
        return tr("common.unknown")
    return tr("common.yes") if value else tr("common.no")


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
