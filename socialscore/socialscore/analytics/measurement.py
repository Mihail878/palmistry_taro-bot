"""Измерение, которого может не быть.

Вместо ``int`` с нулём-заглушкой по коду ходит ``Measurement``:
либо значение, либо причина его отсутствия. Из-за этого невозможно
случайно показать «0 просмотров» там, где просмотры просто недоступны.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from socialscore.core.capabilities import Availability


@dataclass(frozen=True, slots=True)
class Measurement:
    value: Any | None
    availability: Availability
    note_key: str | None = None
    detail: dict[str, Any] | None = None

    @property
    def is_present(self) -> bool:
        return self.value is not None

    def map(self, func) -> Measurement:
        """Применяет функцию к значению, сохраняя причину отсутствия."""
        if self.value is None:
            return self
        return Measurement(
            value=func(self.value),
            availability=self.availability,
            note_key=self.note_key,
            detail=self.detail,
        )


def measured(value: Any, *, note_key: str | None = None, **detail: Any) -> Measurement:
    return Measurement(
        value=value,
        availability=Availability.AVAILABLE,
        note_key=note_key,
        detail=detail or None,
    )


def absent(
    availability: Availability, note_key: str | None = None, **detail: Any
) -> Measurement:
    return Measurement(
        value=None, availability=availability, note_key=note_key, detail=detail or None
    )
