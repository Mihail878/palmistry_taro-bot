"""Проводка бота: каждая кнопка обязана вести к обработчику.

Требование проекта — не оставлять кнопок, которые ничего не делают.
Тест обходит все клавиатуры, достаёт callback_data и проверяет,
что диспетчер находит для неё хендлер.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from aiogram import Dispatcher
from aiogram.dispatcher.event.handler import HandlerObject
from aiogram.types import Chat
from aiogram.types import User as TgUser

from socialscore.bot.keyboards import (
    ChannelCB,
    MenuCB,
    back_keyboard,
    channel_actions_keyboard,
    channel_list_keyboard,
    channels_empty_keyboard,
    main_menu_keyboard,
)
from socialscore.bot.keyboards.callbacks import NOTES, NoteCB
from socialscore.bot.keyboards.menu import MENU_SECTIONS
from socialscore.db.models import ConnectedAccount, Platform
from socialscore.locales import Translator

TR = Translator("ru")


@pytest.fixture
def dispatcher(wired_dispatcher) -> Dispatcher:
    return wired_dispatcher[0]


def _callback_handlers(dp: Dispatcher) -> list[HandlerObject]:
    handlers: list[HandlerObject] = []
    for router in dp.sub_routers:
        handlers.extend(router.callback_query.handlers)
    handlers.extend(dp.callback_query.handlers)
    return handlers


def _fake_callback(data: str):
    from aiogram.types import CallbackQuery, Message

    user = TgUser(id=1, is_bot=False, first_name="Т")
    chat = Chat(id=1, type="private")
    message = Message(
        message_id=1, date=datetime.now(UTC), chat=chat, from_user=user, text="x"
    )
    return CallbackQuery(
        id="1", from_user=user, chat_instance="1", data=data, message=message
    )


async def _is_handled(dp: Dispatcher, data: str) -> bool:
    """Ищет хендлер так же, как это делает aiogram при реальном апдейте."""
    callback = _fake_callback(data)
    for handler in _callback_handlers(dp):
        matched = True
        for filter_object in handler.filters or ():
            result = filter_object.call(callback)
            if hasattr(result, "__await__"):
                result = await result
            if not result:
                matched = False
                break
        if matched:
            return True
    return False


def _collect_callbacks(markup) -> list[str]:
    return [
        button.callback_data
        for row in markup.inline_keyboard
        for button in row
        if button.callback_data
    ]


async def test_every_main_menu_button_has_a_handler(dispatcher: Dispatcher) -> None:
    for data in _collect_callbacks(main_menu_keyboard(TR)):
        assert await _is_handled(dispatcher, data), f"кнопка без обработчика: {data}"


def test_main_menu_covers_every_declared_section() -> None:
    markup = main_menu_keyboard(TR)
    packed = set(_collect_callbacks(markup))
    for section, _ in MENU_SECTIONS:
        assert MenuCB(section=section).pack() in packed


def test_main_menu_has_seven_sections_from_the_spec() -> None:
    """Меню первого этапа: каналы, профиль, рейтинг, сравнение, история, PRO, настройки."""
    required = {
        "channels",
        "profile",
        "rating",
        "compare",
        "history",
        "pro",
        "settings",
    }
    assert required <= {section for section, _ in MENU_SECTIONS}


async def test_channel_keyboards_are_wired(dispatcher: Dispatcher) -> None:
    account = ConnectedAccount(
        id=7, user_id=1, platform=Platform.TELEGRAM, external_id="-100", title="Канал"
    )
    keyboards = [
        channels_empty_keyboard(TR),
        channel_list_keyboard([account], TR, can_add=True),
        channel_actions_keyboard(7, TR, show_activity_chart=True),
        back_keyboard(TR),
    ]
    for markup in keyboards:
        for data in _collect_callbacks(markup):
            assert await _is_handled(dispatcher, data), f"кнопка без обработчика: {data}"


async def test_every_note_code_is_handled(dispatcher: Dispatcher) -> None:
    for code in NOTES:
        data = NoteCB(code=code).pack()
        assert await _is_handled(dispatcher, data), code


def test_callback_data_fits_telegram_limit() -> None:
    """Telegram обрывает callback_data длиннее 64 байт."""
    samples = [
        MenuCB(section="settings").pack(),
        ChannelCB(action="open", account_id=2_147_483_647).pack(),
        NoteCB(code="views").pack(),
    ]
    for data in samples:
        assert len(data.encode()) <= 64, data


def test_dispatcher_subscribes_to_required_update_types(
    dispatcher: Dispatcher,
) -> None:
    """Без message_reaction_count реакции каналов не придут вовсе.

    Роутеры — модульные синглтоны, поэтому диспетчер переиспользуется:
    повторная регистрация тех же роутеров в aiogram запрещена.
    """
    used = set(dispatcher.resolve_used_update_types())
    assert {"channel_post", "message_reaction_count", "my_chat_member"} <= used
