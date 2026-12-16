"""Фабрики callback_data.

Telegram ограничивает callback_data 64 байтами, поэтому префиксы короткие.
Типизированные фабрики aiogram избавляют от ручного разбора строк.
"""

from __future__ import annotations

from aiogram.filters.callback_data import CallbackData


class MenuCB(CallbackData, prefix="m"):
    section: str
    """main | channels | profile | rating | compare | history | pro | settings | help"""


class ChannelCB(CallbackData, prefix="ch"):
    action: str
    """list | add | open | subs | acts | csv | top | why | rm | rmok"""
    account_id: int = 0


class ProfileCB(CallbackData, prefix="pf"):
    action: str
    """intro | me | breakdown"""
    target_id: int = 0


class RatingCB(CallbackData, prefix="rt"):
    action: str
    """intro | profile | channels | explain"""
    account_id: int = 0


class CompareCB(CallbackData, prefix="cp"):
    action: str
    """start | pick_left | pick_right | run"""
    left_id: int = 0
    right_id: int = 0


class HistoryCB(CallbackData, prefix="hs"):
    action: str
    """list | open | chart"""
    account_id: int = 0
    days: int = 30


class ProCB(CallbackData, prefix="pr"):
    action: str
    """card | buy"""


class SettingsCB(CallbackData, prefix="st"):
    action: str
    """card | lang | notify | data | delete | delete_ok"""


class NoteCB(CallbackData, prefix="nt"):
    """Пояснение, почему метрики нет. ``code`` — короткий ключ из NOTES."""

    code: str


# Короткий код → (ключ пояснения, ключ законной альтернативы).
NOTES: dict[str, tuple[str, str | None]] = {
    "views": ("note.views_unavailable", "alt.views"),
    "fwd": ("note.forwards_unavailable", "alt.forwards"),
    "grw": ("note.growth_needs_history", None),
    "pst": ("note.posts_since_connect", None),
    "rct": ("note.reactions_since_connect", None),
    "3rd": ("note.third_party_unavailable", "alt.third_party"),
    "gft": ("note.gifts_public_only", None),
    "tgr": ("note.telegram_rating_official", None),
    "ig": ("note.instagram_next_stage", None),
}
