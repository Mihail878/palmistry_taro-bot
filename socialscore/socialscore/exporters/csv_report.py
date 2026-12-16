"""Выгрузка статистики канала в CSV (функция тарифа PRO).

Файл открывается в Excel и Google Sheets, поэтому:

* в начале стоит BOM — иначе Excel в Windows покажет кириллицу абракадаброй;
* разделитель объявлен строкой ``sep=;`` — русская локаль Excel ждёт
  точку с запятой, а не запятую;
* дробных чисел в файле нет, так что про разделитель дробной части
  договариваться не приходится.

Дни без среза в файл не попадают, а недоступные метрики не попадают
в колонки вовсе: пустая клетка честнее нуля, а колонка «просмотры»,
которой неоткуда взяться, вводила бы в заблуждение.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date

DELIMITER = ";"
BOM = "\ufeff"


@dataclass(frozen=True, slots=True)
class ChannelCsvRow:
    day: date
    subscribers: int | None
    daily_change: int | None
    posts: int
    reactions: int


@dataclass(frozen=True, slots=True)
class ChannelCsvReport:
    title: str
    username: str | None
    rows: list[ChannelCsvRow]

    @property
    def filename(self) -> str:
        stem = (self.username or "channel").lstrip("@")
        last = self.rows[-1].day.isoformat() if self.rows else "empty"
        return f"socialscore_{stem}_{last}.csv"


def build_channel_csv(report: ChannelCsvReport, header: list[str]) -> bytes:
    """Собирает CSV. ``header`` приходит переведённым из слоя локалей."""
    buffer = io.StringIO()
    buffer.write(f"sep={DELIMITER}\n")
    writer = csv.writer(buffer, delimiter=DELIMITER, lineterminator="\n")
    writer.writerow(header)
    for row in report.rows:
        writer.writerow(
            [
                row.day.isoformat(),
                "" if row.subscribers is None else row.subscribers,
                "" if row.daily_change is None else row.daily_change,
                row.posts,
                row.reactions,
            ]
        )
    return (BOM + buffer.getvalue()).encode("utf-8")
