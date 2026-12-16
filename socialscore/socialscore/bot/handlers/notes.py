"""Объяснения «почему нет данных».

Каждое ограничение объясняется один раз и в одном месте:
причина + законный способ получить метрику, если он есть.
"""

from __future__ import annotations

from aiogram import Router
from aiogram.types import CallbackQuery

from socialscore.bot.keyboards.callbacks import NOTES, NoteCB
from socialscore.bot.keyboards.common import back_keyboard
from socialscore.bot.ui.render import show
from socialscore.locales import Translator

router = Router(name="notes")


@router.callback_query(NoteCB.filter())
async def explain(
    callback: CallbackQuery, callback_data: NoteCB, tr: Translator
) -> None:
    entry = NOTES.get(callback_data.code)
    if entry is None:
        await callback.answer(tr("common.not_found"))
        return

    note_key, alternative_key = entry
    parts = [f"ℹ️ <b>{tr('common.why_title')}</b>", "━━━━━━━━━━━━━━━━━━━━"]
    parts.append(tr(note_key, interval=60))
    if alternative_key:
        parts.extend(["", tr(alternative_key)])
    await show(callback, "\n".join(parts), back_keyboard(tr))
