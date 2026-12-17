"""Сбор данных из апдейтов Telegram.

Это единственный способ получить посты и реакции канала через Bot API:
Telegram присылает их боту-администратору по мере появления.
Прошлое канала получить нельзя — бот честно считает с момента подключения.
"""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import ChatMemberUpdated, Message, MessageReactionCountUpdated
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.bot.ui.format import esc, truncate
from socialscore.core.logging import get_logger
from socialscore.db.base import utcnow
from socialscore.db.models import User
from socialscore.db.repositories import (
    AccountRepository,
    PostRepository,
    UserRepository,
)
from socialscore.locales import Translator

router = Router(name="collectors")
logger = get_logger(__name__)


@router.channel_post()
async def collect_channel_post(message: Message, session: AsyncSession) -> None:
    """Сохраняет вышедший пост канала."""
    accounts = await AccountRepository(session).find_any_by_external(
        str(message.chat.id)
    )
    if not accounts:
        return  # канал никем не подключён — ничего не храним

    posts = PostRepository(session)
    link = _post_link(message)
    for account in accounts:
        await posts.upsert(
            account.id,
            message.message_id,
            published_at=message.date or utcnow(),
            text_preview=truncate(message.text or message.caption, 280),
            content_type=message.content_type,
            has_media=bool(message.photo or message.video or message.document),
            media_group_id=message.media_group_id,
            link=link,
            is_forwarded_in=bool(getattr(message, "forward_origin", None)),
        )
    logger.info(
        "post_collected", chat_id=message.chat.id, message_id=message.message_id
    )


@router.message_reaction_count()
async def collect_reactions(
    update: MessageReactionCountUpdated, session: AsyncSession
) -> None:
    """Обновляет счётчики реакций поста.

    Telegram присылает только агрегированные счётчики, без авторов реакций —
    в каналах реакции анонимны.
    """
    accounts = await AccountRepository(session).find_any_by_external(
        str(update.chat.id)
    )
    if not accounts:
        return

    breakdown: dict[str, int] = {}
    for reaction in update.reactions:
        emoji = getattr(reaction.type, "emoji", None) or getattr(
            reaction.type, "custom_emoji_id", "custom"
        )
        breakdown[emoji] = breakdown.get(emoji, 0) + reaction.total_count
    total = sum(breakdown.values())

    posts = PostRepository(session)
    for account in accounts:
        post = await posts.get_by_message(account.id, update.message_id)
        if post is None:
            # Пост вышел до подключения бота — создаём запись по факту реакций.
            post = await posts.upsert(
                account.id,
                update.message_id,
                published_at=update.date or utcnow(),
                text_preview=None,
                content_type="unknown",
                has_media=False,
            )
        await posts.set_reactions(post, total=total, breakdown=breakdown)

    logger.info(
        "reactions_collected",
        chat_id=update.chat.id,
        message_id=update.message_id,
        total=total,
    )


@router.my_chat_member(F.chat.type == "channel")
async def bot_rights_changed(
    update: ChatMemberUpdated, session: AsyncSession
) -> None:
    """Следит за правами бота: без админки статистика перестаёт поступать."""
    accounts = await AccountRepository(session).find_any_by_external(
        str(update.chat.id)
    )
    if not accounts:
        return

    is_admin = update.new_chat_member.status in {"administrator", "creator"}
    for account in accounts:
        account.bot_is_admin = is_admin
        account.last_error = None if is_admin else "error.not_admin"
        account.last_checked_at = utcnow()

    logger.info("bot_rights_changed", chat_id=update.chat.id, is_admin=is_admin)

    if not is_admin:
        for account in accounts:
            # Связь user загружаем явно: ленивая подгрузка в async-сессии запрещена.
            owner = await session.get(User, account.user_id)
            if owner is None or not owner.notifications_enabled:
                continue
            try:
                await update.bot.send_message(
                    owner.telegram_id,
                    Translator(owner.locale)(
                        "channels.rights_lost", title=esc(account.public_name)
                    ),
                )
            except Exception as exc:  # noqa: BLE001 - пользователь мог заблокировать бота
                logger.info(
                    "rights_notice_failed", user_id=account.user_id, error=str(exc)
                )


@router.my_chat_member(F.chat.type == "private")
async def user_block_state_changed(
    update: ChatMemberUpdated, session: AsyncSession
) -> None:
    """Пользователь заблокировал бота или вернулся.

    Telegram присылает это событие сам. Без него счётчик заблокировавших
    в служебной сводке всегда показывал бы ноль — то есть врал.
    """
    users = UserRepository(session)
    owner = await users.get_by_telegram_id(update.chat.id)
    if owner is None:
        return
    blocked = update.new_chat_member.status == "kicked"
    if await users.set_blocked(owner, blocked):
        logger.info("user_block_state", user_id=owner.id, blocked=blocked)


def _post_link(message: Message) -> str | None:
    if message.chat.username:
        return f"https://t.me/{message.chat.username}/{message.message_id}"
    internal = str(message.chat.id).removeprefix("-100")
    return f"https://t.me/c/{internal}/{message.message_id}"
