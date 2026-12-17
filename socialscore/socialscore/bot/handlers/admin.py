"""Служебная команда владельца бота.

Команда намеренно не попадает в меню команд: её видят только те, кто
перечислен в ``BOT_ADMIN_IDS``, остальным она просто не отвечает.
"""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.bot.filters import IsAdmin
from socialscore.bot.ui.cards import admin_card
from socialscore.locales import Translator
from socialscore.services import AdminService

router = Router(name="admin")


@router.message(Command("stats"), IsAdmin())
async def cmd_stats(message: Message, session: AsyncSession, tr: Translator) -> None:
    stats = await AdminService(session).collect()
    await message.answer(admin_card(stats, tr))
