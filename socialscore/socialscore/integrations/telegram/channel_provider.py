"""Данные о канале через официальный Telegram Bot API.

Используются только документированные методы: getChat, getChatMemberCount,
getChatMember. Никаких обходов авторизации и парсинга веб-версии.
"""

from __future__ import annotations

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.types import ChatMemberAdministrator, ChatMemberOwner

from socialscore.core.capabilities import CHANNEL_CAPABILITIES, Capability
from socialscore.core.errors import ChannelAccessError
from socialscore.core.logging import get_logger
from socialscore.db.models.account import Platform
from socialscore.integrations.base import AdminCheck, ChannelProfile

logger = get_logger(__name__)


class TelegramChannelProvider:
    """Реализация ChannelDataProvider поверх aiogram."""

    platform = Platform.TELEGRAM

    def __init__(self, bot: Bot) -> None:
        self._bot = bot

    # ── права ────────────────────────────────────────────────────────
    async def check_admin(self, external_id: str) -> AdminCheck:
        """Проверяет, что бот — администратор канала.

        Без админских прав Telegram не присылает боту ни посты канала,
        ни счётчики реакций, поэтому это обязательный шаг подключения.
        """
        chat_id = self._as_chat_id(external_id)
        try:
            member = await self._bot.get_chat_member(
                chat_id=chat_id, user_id=self._bot.id
            )
        except TelegramForbiddenError as exc:
            raise ChannelAccessError("error.bot_not_in_chat", detail=str(exc)) from exc
        except TelegramBadRequest as exc:
            raise ChannelAccessError("error.chat_not_found", detail=str(exc)) from exc
        except TelegramAPIError as exc:  # pragma: no cover - сетевые сбои
            logger.warning("check_admin_failed", chat_id=chat_id, error=str(exc))
            raise ChannelAccessError("error.api_error", detail=str(exc)) from exc

        if isinstance(member, ChatMemberOwner):
            return AdminCheck(
                is_admin=True,
                status=member.status,
                can_post_messages=True,
                can_change_info=True,
                can_invite_users=True,
                can_edit_messages=True,
                rights={"owner": True},
            )
        if isinstance(member, ChatMemberAdministrator):
            rights = {
                "can_post_messages": member.can_post_messages,
                "can_edit_messages": member.can_edit_messages,
                "can_change_info": member.can_change_info,
                "can_invite_users": member.can_invite_users,
                "can_delete_messages": member.can_delete_messages,
                "can_manage_chat": member.can_manage_chat,
            }
            return AdminCheck(
                is_admin=True,
                status=member.status,
                can_post_messages=member.can_post_messages,
                can_change_info=member.can_change_info,
                can_invite_users=member.can_invite_users,
                can_edit_messages=member.can_edit_messages,
                rights=rights,
            )
        return AdminCheck(is_admin=False, status=member.status)

    # ── паспорт канала ───────────────────────────────────────────────
    async def fetch_profile(self, external_id: str) -> ChannelProfile:
        chat_id = self._as_chat_id(external_id)
        try:
            chat = await self._bot.get_chat(chat_id)
        except TelegramForbiddenError as exc:
            raise ChannelAccessError("error.bot_not_in_chat", detail=str(exc)) from exc
        except TelegramBadRequest as exc:
            raise ChannelAccessError("error.chat_not_found", detail=str(exc)) from exc
        except TelegramAPIError as exc:  # pragma: no cover
            raise ChannelAccessError("error.api_error", detail=str(exc)) from exc

        try:
            subscribers = await self.fetch_subscribers(str(chat.id))
        except ChannelAccessError:
            # getChat ответил, а счётчик — нет: отдаём паспорт канала
            # без числа подписчиков вместо полного отказа.
            subscribers = None
        reactions = getattr(chat, "available_reactions", None)
        available = (
            tuple(
                getattr(r, "emoji", None) or getattr(r, "custom_emoji_id", "custom")
                for r in reactions
            )
            if reactions
            else None
        )
        return ChannelProfile(
            external_id=str(chat.id),
            title=chat.title,
            username=chat.username,
            description=getattr(chat, "description", None),
            subscribers=subscribers,
            invite_link=getattr(chat, "invite_link", None),
            linked_chat_id=getattr(chat, "linked_chat_id", None),
            has_visible_history=getattr(chat, "has_visible_history", None),
            max_reaction_count=getattr(chat, "max_reaction_count", None),
            available_reactions=available,
            accent_color_id=getattr(chat, "accent_color_id", None),
            profile_accent_color_id=getattr(chat, "profile_accent_color_id", None),
            emoji_status_custom_emoji_id=getattr(
                chat, "emoji_status_custom_emoji_id", None
            ),
            unrestrict_boost_count=getattr(chat, "unrestrict_boost_count", None),
            has_photo=getattr(chat, "photo", None) is not None,
            is_forum=getattr(chat, "is_forum", None),
        )

    async def fetch_subscribers(self, external_id: str) -> int | None:
        """Число подписчиков.

        Разделяем два разных случая, которые нельзя путать:

        * потеря доступа (бота исключили, канал удалён) — ``ChannelAccessError``,
          чтобы вызывающий код пометил канал и предупредил владельца;
        * временный сбой API — ``None``, то есть «в этот раз не измерили».
          Ноль не возвращается никогда: это была бы выдуманная цифра.
        """
        try:
            return await self._bot.get_chat_member_count(self._as_chat_id(external_id))
        except TelegramForbiddenError as exc:
            raise ChannelAccessError("error.bot_not_in_chat", detail=str(exc)) from exc
        except TelegramBadRequest as exc:
            raise ChannelAccessError("error.chat_not_found", detail=str(exc)) from exc
        except TelegramAPIError as exc:
            logger.warning(
                "subscribers_unavailable", chat_id=external_id, error=str(exc)
            )
            return None

    async def resolve(self, raw: str) -> ChannelProfile:
        """Разбирает пользовательский ввод: @username, ссылка t.me или chat_id."""
        return await self.fetch_profile(self.normalize_input(raw))

    # ── вспомогательное ──────────────────────────────────────────────
    @staticmethod
    def normalize_input(raw: str) -> str:
        """Приводит ввод к виду, который понимает Bot API."""
        value = raw.strip()
        for prefix in (
            "https://t.me/",
            "http://t.me/",
            "t.me/",
            "https://telegram.me/",
            "telegram.me/",
        ):
            if value.lower().startswith(prefix):
                value = value[len(prefix) :]
                break
        value = value.split("?", 1)[0].rstrip("/")
        if value.startswith(("+", "joinchat/")):
            # Приватная ссылка-приглашение: Bot API не резолвит её в chat_id.
            raise ChannelAccessError("error.private_invite_link")
        if value.startswith("@"):
            return value
        if value.lstrip("-").isdigit():
            return value
        return f"@{value}"

    @staticmethod
    def _as_chat_id(external_id: str) -> int | str:
        value = external_id.strip()
        return int(value) if value.lstrip("-").isdigit() else value

    def capabilities(self) -> dict[str, Capability]:
        return CHANNEL_CAPABILITIES
