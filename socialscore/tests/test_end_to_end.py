"""Сквозной прогон: настоящие апдейты через настоящий диспетчер.

Telegram подменяется фальшивой сессией: она возвращает заранее заданные
ответы API и записывает всё, что бот попытался отправить. Так проверяется
не отдельная функция, а весь путь — апдейт → middleware → хендлер → ответ.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import TelegramMethod
from aiogram.types import (
    CallbackQuery,
    Chat,
    ChatMemberOwner,
    Message,
    MessageReactionCountUpdated,
    ReactionCount,
    ReactionTypeEmoji,
    Update,
    User,
)

from socialscore.bot.keyboards import ChannelCB, MenuCB
from socialscore.db.base import Base
from socialscore.db.models import ConnectedAccount
from socialscore.db.repositories import AccountRepository, PostRepository
from socialscore.db.session import create_engine, create_session_factory

BOT_ID = 5_000_000
USER_ID = 777_000
CHANNEL_ID = -1_001_234_567_890


class FakeSession(BaseSession):
    """Подставная сессия Telegram: ничего не шлёт, всё записывает."""

    def __init__(self) -> None:
        super().__init__()
        self.sent: list[TelegramMethod] = []
        self.responses: dict[str, Any] = {}

    def set(self, method_name: str, value: Any) -> None:
        self.responses[method_name] = value

    async def close(self) -> None:  # pragma: no cover
        return None

    async def stream_content(self, *args: Any, **kwargs: Any):  # pragma: no cover
        yield b""

    async def make_request(
        self, bot: Bot, method: TelegramMethod, timeout: int | None = None
    ) -> Any:
        self.sent.append(method)
        name = type(method).__name__
        result = (
            self.responses[name]
            if name in self.responses
            else self._default_for(name, method)
        )
        # Настоящая сессия привязывает ответ к боту; без этого
        # message.edit_text() у вызывающего кода не сработает.
        return result.as_(bot) if hasattr(result, "as_") else result

    def _default_for(self, name: str, method: TelegramMethod) -> Any:
        if name in {"SendMessage", "EditMessageText", "SendPhoto"}:
            return Message(
                message_id=1,
                date=datetime.now(UTC),
                chat=Chat(id=USER_ID, type="private"),
                text=getattr(method, "text", None) or getattr(method, "caption", ""),
            )
        if name == "GetMe":
            return User(
                id=BOT_ID, is_bot=True, first_name="SocialScore", username="ss_bot"
            )
        return True

    # ── помощники для проверок ────────────────────────────────────
    def texts(self) -> list[str]:
        out: list[str] = []
        for method in self.sent:
            text = getattr(method, "text", None) or getattr(method, "caption", None)
            if text:
                out.append(text)
        return out

    def last_text(self) -> str:
        texts = self.texts()
        assert texts, "бот ничего не отправил"
        return texts[-1]

    def method_names(self) -> list[str]:
        return [type(m).__name__ for m in self.sent]


@pytest.fixture
async def stack(tmp_path, wired_dispatcher):
    """Бот с поддельной сессией и чистая база на каждый тест."""
    dp, middleware = wired_dispatcher
    dp.fsm.storage = MemoryStorage()  # состояния не текут между тестами

    session = FakeSession()
    bot = Bot(
        token=f"{BOT_ID}:TEST",
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    engine = create_engine(f"sqlite+aiosqlite:///{tmp_path / 'e2e.sqlite3'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)
    middleware._factory = factory

    yield bot, dp, session, factory

    await bot.session.close()
    await engine.dispose()


# ── конструкторы апдейтов ──────────────────────────────────────────
_update_id = 0


def _next_id() -> int:
    global _update_id
    _update_id += 1
    return _update_id


def user_message(text: str) -> Update:
    return Update(
        update_id=_next_id(),
        message=Message(
            message_id=_next_id(),
            date=datetime.now(UTC),
            chat=Chat(id=USER_ID, type="private"),
            from_user=User(
                id=USER_ID, is_bot=False, first_name="Тест", username="tester"
            ),
            text=text,
        ),
    )


def button(data: str) -> Update:
    return Update(
        update_id=_next_id(),
        callback_query=CallbackQuery(
            id=str(_next_id()),
            from_user=User(
                id=USER_ID, is_bot=False, first_name="Тест", username="tester"
            ),
            chat_instance="ci",
            data=data,
            message=Message(
                message_id=1,
                date=datetime.now(UTC),
                chat=Chat(id=USER_ID, type="private"),
                text="prev",
            ),
        ),
    )


def channel_post(message_id: int, text: str) -> Update:
    return Update(
        update_id=_next_id(),
        channel_post=Message(
            message_id=message_id,
            date=datetime.now(UTC),
            chat=Chat(id=CHANNEL_ID, type="channel", title="Демо", username="demo"),
            text=text,
        ),
    )


def reactions(message_id: int, emoji: str, count: int) -> Update:
    return Update(
        update_id=_next_id(),
        message_reaction_count=MessageReactionCountUpdated(
            chat=Chat(id=CHANNEL_ID, type="channel", title="Демо"),
            message_id=message_id,
            date=datetime.now(UTC),
            reactions=[
                ReactionCount(type=ReactionTypeEmoji(emoji=emoji), total_count=count)
            ],
        ),
    )


def channel_chat(**overrides: Any) -> Chat:
    data: dict[str, Any] = {
        "id": CHANNEL_ID,
        "type": "channel",
        "title": "Демо-канал",
        "username": "demo",
        "description": "Описание канала длиной больше двадцати символов",
        "max_reaction_count": 11,
    }
    data.update(overrides)
    return Chat(**data)


# ── сценарии ───────────────────────────────────────────────────────
async def test_start_creates_user_and_shows_menu(stack) -> None:
    bot, dp, session, factory = stack

    await dp.feed_update(bot, user_message("/start"))

    texts = session.texts()
    assert any("SocialScore" in t for t in texts)
    assert any("Аналитика канала" in t or "Тариф" in t for t in texts)

    from socialscore.db.repositories import UserRepository

    async with factory() as db:
        user = await UserRepository(db).get_by_telegram_id(USER_ID)
        assert user is not None and user.username == "tester"


async def test_menu_sections_all_answer(stack) -> None:
    """Ни один раздел меню не остаётся без ответа."""
    bot, dp, session, _ = stack
    await dp.feed_update(bot, user_message("/start"))

    for section in (
        "channels",
        "profile",
        "rating",
        "compare",
        "history",
        "pro",
        "settings",
        "help",
    ):
        before = len(session.sent)
        await dp.feed_update(bot, button(MenuCB(section=section).pack()))
        assert len(session.sent) > before, f"раздел {section} ничего не ответил"


async def test_help_explains_missing_views(stack) -> None:
    bot, dp, session, _ = stack
    await dp.feed_update(bot, user_message("/help"))
    text = session.last_text()
    assert "просмотров" in text.lower()
    assert "MTProto" in text


async def test_connect_channel_flow(stack) -> None:
    """Полный путь: меню → подключить → прислать @username → карточка."""
    bot, dp, session, factory = stack
    session.set("GetChat", channel_chat())
    session.set("GetChatMemberCount", 12_345)
    session.set(
        "GetChatMember",
        ChatMemberOwner(
            status="creator",
            user=User(id=BOT_ID, is_bot=True, first_name="bot"),
            is_anonymous=False,
        ),
    )

    await dp.feed_update(bot, user_message("/start"))
    await dp.feed_update(bot, button(ChannelCB(action="add").pack()))
    assert "администратором" in session.last_text()

    await dp.feed_update(bot, user_message("@demo"))
    assert "подключён" in session.last_text().lower()
    assert "12\u00a0345" in session.last_text()

    async with factory() as db:
        accounts = await AccountRepository(db).find_any_by_external(str(CHANNEL_ID))
        assert len(accounts) == 1
        assert accounts[0].bot_is_admin is True


async def test_connect_rejects_non_admin_bot(stack) -> None:
    """Без админских прав канал не подключается, запись не создаётся."""
    from aiogram.types import ChatMemberMember

    bot, dp, session, factory = stack
    session.set("GetChat", channel_chat())
    session.set("GetChatMemberCount", 100)
    session.set(
        "GetChatMember",
        ChatMemberMember(
            status="member", user=User(id=BOT_ID, is_bot=True, first_name="bot")
        ),
    )

    await dp.feed_update(bot, user_message("/start"))
    await dp.feed_update(bot, button(ChannelCB(action="add").pack()))
    await dp.feed_update(bot, user_message("@demo"))

    assert "не администратор" in session.last_text()
    async with factory() as db:
        assert await AccountRepository(db).find_any_by_external(str(CHANNEL_ID)) == []


async def test_posts_and_reactions_are_collected(stack) -> None:
    """Посты и реакции приходят апдейтами и попадают в карточку канала."""
    bot, dp, session, factory = stack
    session.set("GetChat", channel_chat())
    session.set("GetChatMemberCount", 10_000)
    session.set(
        "GetChatMember",
        ChatMemberOwner(
            status="creator",
            user=User(id=BOT_ID, is_bot=True, first_name="bot"),
            is_anonymous=False,
        ),
    )

    await dp.feed_update(bot, user_message("/start"))
    await dp.feed_update(bot, button(ChannelCB(action="add").pack()))
    await dp.feed_update(bot, user_message("@demo"))

    await dp.feed_update(bot, channel_post(101, "Первый пост канала"))
    await dp.feed_update(bot, channel_post(102, "Второй пост канала"))
    await dp.feed_update(bot, reactions(101, "👍", 42))

    async with factory() as db:
        account = (await AccountRepository(db).find_any_by_external(str(CHANNEL_ID)))[0]
        posts = PostRepository(db)
        assert await posts.count(account.id) == 2
        assert await posts.reactions_sum(account.id) == 42
        account_id = account.id

    await dp.feed_update(bot, button(ChannelCB(action="open", account_id=account_id).pack()))
    card = session.last_text()
    assert "<b>2</b> публикации" in card
    assert "<b>42</b> реакции" in card
    assert "Просмотров и пересылок в Bot API нет" in card


async def test_channel_card_never_shows_fake_views(stack) -> None:
    bot, dp, session, factory = stack
    session.set("GetChat", channel_chat())
    session.set("GetChatMemberCount", 10_000)
    session.set(
        "GetChatMember",
        ChatMemberOwner(
            status="creator",
            user=User(id=BOT_ID, is_bot=True, first_name="bot"),
            is_anonymous=False,
        ),
    )
    await dp.feed_update(bot, user_message("/start"))
    await dp.feed_update(bot, button(ChannelCB(action="add").pack()))
    await dp.feed_update(bot, user_message("@demo"))

    async with factory() as db:
        account_id = (
            await AccountRepository(db).find_any_by_external(str(CHANNEL_ID))
        )[0].id

    await dp.feed_update(bot, button(ChannelCB(action="open", account_id=account_id).pack()))
    card = session.last_text()
    assert "Просмотров и пересылок в Bot API нет" in card
    # Ни нуля, ни правдоподобного числа вместо отсутствующих данных.
    for fake in ("Просмотры: <b>0</b>", "Пересылки: <b>0</b>", "👁 0"):
        assert fake not in card
    # «Почему нет данных» объясняется по кнопке.
    await dp.feed_update(bot, button("nt:views"))
    assert "stats.getBroadcastStats" in session.last_text()


async def test_foreign_account_id_is_not_accessible(stack) -> None:
    """Подбор account_id в callback_data не открывает чужой канал."""
    bot, dp, session, factory = stack
    async with factory() as db:
        from socialscore.db.models import Platform
        from socialscore.db.models import User as UserModel

        other = UserModel(telegram_id=999_999, locale="ru")
        db.add(other)
        await db.flush()
        db.add(
            ConnectedAccount(
                user_id=other.id,
                platform=Platform.TELEGRAM,
                external_id="-100999",
                title="Чужой",
                bot_is_admin=True,
            )
        )
        await db.commit()

    await dp.feed_update(bot, user_message("/start"))
    before = session.method_names().count("GetChat")
    await dp.feed_update(bot, button(ChannelCB(action="open", account_id=1).pack()))

    # До Telegram дело не дошло — доступ отклонён на уровне запроса к БД.
    assert session.method_names().count("GetChat") == before


async def test_language_switch_changes_interface(stack) -> None:
    bot, dp, session, _ = stack
    from socialscore.bot.keyboards import SettingsCB

    await dp.feed_update(bot, user_message("/start"))
    await dp.feed_update(bot, button(MenuCB(section="settings").pack()))
    assert "Настройки" in session.last_text()

    await dp.feed_update(bot, button(SettingsCB(action="lang").pack()))
    assert "Settings" in session.last_text()
    assert "Language" in session.last_text()


async def test_pro_purchase_is_honest_while_payments_disabled(stack) -> None:
    bot, dp, session, _ = stack
    from socialscore.bot.keyboards import ProCB

    await dp.feed_update(bot, user_message("/start"))
    await dp.feed_update(bot, button(ProCB(action="buy").pack()))

    text = session.last_text()
    assert "выключен" in text
    assert "SendInvoice" not in session.method_names()


async def test_successful_payment_activates_pro(stack) -> None:
    """Подтверждённый платёж включает PRO и не дублируется при повторе."""
    from aiogram.types import SuccessfulPayment

    from socialscore.db.models import Plan
    from socialscore.db.repositories import SubscriptionRepository, UserRepository

    bot, dp, session, factory = stack
    await dp.feed_update(bot, user_message("/start"))

    payment_update = Update(
        update_id=_next_id(),
        message=Message(
            message_id=_next_id(),
            date=datetime.now(UTC),
            chat=Chat(id=USER_ID, type="private"),
            from_user=User(id=USER_ID, is_bot=False, first_name="Тест"),
            successful_payment=SuccessfulPayment(
                currency="XTR",
                total_amount=499,
                invoice_payload=f"pro:{USER_ID}:1",
                telegram_payment_charge_id="charge-e2e-1",
                provider_payment_charge_id="prov-1",
            ),
        ),
    )

    await dp.feed_update(bot, payment_update)
    assert "PRO активирован" in session.last_text()

    async with factory() as db:
        user = await UserRepository(db).get_by_telegram_id(USER_ID)
        assert await SubscriptionRepository(db).current_plan(user.id) is Plan.PRO

    # Повторная доставка того же платежа не создаёт вторую подписку.
    await dp.feed_update(bot, payment_update)
    assert "уже активен" in session.last_text()


# ── служебная команда владельца ────────────────────────────────────
async def test_stats_is_silent_for_a_stranger(stack) -> None:
    """Чужому /stats не отвечает вовсе — команды как будто не существует."""
    bot, dp, session, _ = stack
    await dp.feed_update(bot, user_message("/start"))
    before = len(session.sent)

    await dp.feed_update(bot, user_message("/stats"))
    assert len(session.sent) == before, session.texts()[before:]


async def test_stats_answers_the_owner(stack, monkeypatch) -> None:
    bot, dp, session, _ = stack
    from socialscore.config import Settings

    monkeypatch.setitem(
        dp.workflow_data,
        "settings",
        Settings(
            _env_file=None,
            bot_token=f"{BOT_ID}:TEST",
            database_url="sqlite+aiosqlite:///:memory:",
            bot_admin_ids=[USER_ID],
        ),
    )

    await dp.feed_update(bot, user_message("/start"))
    await dp.feed_update(bot, user_message("/stats"))

    card = session.last_text()
    assert "Служебная сводка" in card
    assert "Пользователей" in card
    # Пользователь /start уже создан, значит счётчик не нулевой и не выдуман.
    assert "<pre>" in card
    assert "admin." not in card


# ── история сравнений ──────────────────────────────────────────────
async def test_comparison_history_is_reachable(stack) -> None:
    """Сравнения сохранялись, но показать их было негде — проверяем, что теперь есть."""
    from socialscore.db.models import Plan, Platform, Subscription, SubscriptionStatus
    from socialscore.db.repositories import ComparisonRepository, UserRepository

    bot, dp, session, factory = stack
    await dp.feed_update(bot, user_message("/start"))

    async with factory() as db:
        user = await UserRepository(db).get_by_telegram_id(USER_ID)
        db.add(
            Subscription(
                user_id=user.id, plan=Plan.PRO, status=SubscriptionStatus.ACTIVE
            )
        )
        left = ConnectedAccount(
            user_id=user.id,
            platform=Platform.TELEGRAM,
            external_id=str(CHANNEL_ID),
            username="left_one",
            title="Левый канал",
        )
        right = ConnectedAccount(
            user_id=user.id,
            platform=Platform.TELEGRAM,
            external_id=str(CHANNEL_ID - 1),
            username="right_one",
            title="Правый канал",
        )
        db.add_all([left, right])
        await db.flush()
        await ComparisonRepository(db).add(
            user_id=user.id,
            left_account_id=left.id,
            right_account_id=right.id,
            left_label="Левый канал",
            right_label="Правый канал",
            winner_account_id=left.id,
            result={"winner": "left"},
        )
        await db.commit()

    await dp.feed_update(bot, button("cp:log:0:0"))
    card = session.last_text()
    assert "Прошлые сравнения" in card
    # Победитель выделен прямо в паре, отдельной колонки нет.
    assert "<b>Левый канал</b> / Правый канал" in card
    assert "compare." not in card

    # Кнопка повтора ведёт на существующее сравнение.
    markups = [
        m.reply_markup
        for m in session.sent
        if getattr(m, "reply_markup", None) is not None
    ]
    data = [b.callback_data for row in markups[-1].inline_keyboard for b in row]
    assert any(d.startswith("cp:run:") for d in data), data


async def test_comparison_history_is_empty_without_comparisons(stack) -> None:
    from socialscore.db.models import Plan, Subscription, SubscriptionStatus
    from socialscore.db.repositories import UserRepository

    bot, dp, session, factory = stack
    await dp.feed_update(bot, user_message("/start"))
    async with factory() as db:
        user = await UserRepository(db).get_by_telegram_id(USER_ID)
        db.add(
            Subscription(
                user_id=user.id, plan=Plan.PRO, status=SubscriptionStatus.ACTIVE
            )
        )
        await db.commit()

    await dp.feed_update(bot, button("cp:log:0:0"))
    assert "ещё ничего не сравнивали" in session.last_text()


async def test_my_data_shows_real_rows_not_a_policy_text(stack) -> None:
    """«Мои данные» должны показывать, что реально лежит в базе."""
    from socialscore.bot.keyboards import SettingsCB
    from socialscore.db.models import Platform
    from socialscore.db.repositories import UserRepository

    bot, dp, session, factory = stack
    await dp.feed_update(bot, user_message("/start"))

    async with factory() as db:
        user = await UserRepository(db).get_by_telegram_id(USER_ID)
        db.add(
            ConnectedAccount(
                user_id=user.id,
                platform=Platform.TELEGRAM,
                external_id=str(CHANNEL_ID),
                title="Мой канал",
            )
        )
        await db.commit()

    await dp.feed_update(bot, button(SettingsCB(action="data").pack()))
    card = session.last_text()
    assert "Мои данные" in card
    assert "Подключено каналов" in card
    assert "<pre>" in card
    # Обещание про пароли остаётся на месте.
    assert "не спрашивает пароли" in card
    assert "data." not in card
