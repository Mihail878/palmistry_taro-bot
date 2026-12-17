"""Режим webhook и служебная команда владельца.

Сеть здесь не нужна: FastAPI-приложение поднимается в памяти через
ASGI-транспорт httpx, а lifespan (который пошёл бы в Telegram) не
запускается — состояние подставляется руками.
"""

from __future__ import annotations

import string
from datetime import UTC, datetime, timedelta

import pytest
from aiogram import Bot, Dispatcher, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message, Update
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from socialscore.bot.filters import IsAdmin
from socialscore.bot.main import Runtime
from socialscore.bot.ui.cards import admin_card
from socialscore.config import Settings
from socialscore.core.security import webhook_secret_from_token
from socialscore.db.base import Base, utcnow
from socialscore.db.models import (
    ChannelSnapshot,
    ConnectedAccount,
    Notification,
    NotificationKind,
    Plan,
    Platform,
    Subscription,
    SubscriptionStatus,
    User,
)
from socialscore.db.session import create_engine
from socialscore.locales import Translator
from socialscore.services import AdminService
from socialscore.web.app import SECRET_HEADER, build_app

TOKEN = "5000000:AAHtestTOKENvalue"
TR = Translator("ru")


def _settings(**extra: object) -> Settings:
    base: dict[str, object] = {
        "_env_file": None,
        "bot_token": TOKEN,
        "database_url": "sqlite+aiosqlite:///:memory:",
        "webhook_url": "https://bot.example.com",
    }
    base.update(extra)
    return Settings(**base)  # type: ignore[arg-type]


class _Collector:
    """Заглушка фонового сборщика: webhook-тестам он не нужен."""

    def __init__(self) -> None:
        self.stopped = False

    def start(self) -> None:  # pragma: no cover - в тестах не вызывается
        pass

    async def stop(self) -> None:
        self.stopped = True


@pytest.fixture
async def wired_app(tmp_path):
    """Приложение с подставленным runtime и диспетчером-регистратором."""
    settings = _settings()
    app = build_app(settings)

    seen: list[Update] = []
    router = Router(name="recorder")

    @router.message()
    async def _record(message: Message) -> None:
        pass

    dp = Dispatcher(storage=MemoryStorage())

    @dp.update.outer_middleware()
    async def _capture(handler, event, data):
        seen.append(event)
        return await handler(event, data)

    dp.include_router(router)

    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    engine = create_engine(f"sqlite+aiosqlite:///{tmp_path / 'web.sqlite3'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    app.state.runtime = Runtime(
        settings=settings,
        bot=bot,
        dispatcher=dp,
        collector=_Collector(),  # type: ignore[arg-type]
        engine=engine,
    )
    app.state.ready = True

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, app, seen

    await bot.session.close()
    await engine.dispose()


def _update(update_id: int = 1) -> dict:
    return {
        "update_id": update_id,
        "message": {
            "message_id": 10,
            "date": int(datetime.now(UTC).timestamp()),
            "chat": {"id": 42, "type": "private"},
            "from": {"id": 42, "is_bot": False, "first_name": "Тест"},
            "text": "привет",
        },
    }


# ── секрет webhook'а ───────────────────────────────────────────────
def test_webhook_secret_fits_telegram_charset() -> None:
    secret = webhook_secret_from_token(TOKEN)
    allowed = set(string.ascii_letters + string.digits + "_-")
    assert 1 <= len(secret) <= 256
    assert set(secret) <= allowed


def test_webhook_secret_differs_per_token() -> None:
    assert webhook_secret_from_token(TOKEN) != webhook_secret_from_token(TOKEN + "x")


def test_webhook_secret_is_not_the_token() -> None:
    """Секрет уедет в Telegram, поэтому сам токен в нём светиться не должен."""
    secret = webhook_secret_from_token(TOKEN)
    assert TOKEN not in secret
    assert TOKEN.split(":")[1] not in secret


# ── endpoint ───────────────────────────────────────────────────────
async def test_webhook_without_secret_is_rejected(wired_app) -> None:
    client, _, seen = wired_app
    response = await client.post("/telegram/webhook", json=_update())
    assert response.status_code == 403
    assert seen == []


async def test_webhook_with_wrong_secret_is_rejected(wired_app) -> None:
    client, _, seen = wired_app
    response = await client.post(
        "/telegram/webhook", json=_update(), headers={SECRET_HEADER: "nope"}
    )
    assert response.status_code == 403
    assert seen == []


async def test_webhook_with_correct_secret_feeds_dispatcher(wired_app) -> None:
    client, _, seen = wired_app
    response = await client.post(
        "/telegram/webhook",
        json=_update(update_id=77),
        headers={SECRET_HEADER: webhook_secret_from_token(TOKEN)},
    )
    assert response.status_code == 200
    assert [u.update_id for u in seen] == [77]
    assert seen[0].message is not None
    assert seen[0].message.text == "привет"


async def test_webhook_returns_503_before_runtime_is_ready() -> None:
    settings = _settings()
    app = build_app(settings)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/telegram/webhook",
            json=_update(),
            headers={SECRET_HEADER: webhook_secret_from_token(TOKEN)},
        )
    assert response.status_code == 503


async def test_webhook_path_follows_settings() -> None:
    app = build_app(_settings(webhook_path="/hook/socialscore"))
    paths = {route.path for route in app.routes}  # type: ignore[attr-defined]
    assert "/hook/socialscore" in paths
    assert "/telegram/webhook" not in paths


async def test_docs_are_disabled() -> None:
    """Схема API наружу не нужна: это один endpoint для Telegram."""
    app = build_app(_settings())
    paths = {route.path for route in app.routes}  # type: ignore[attr-defined]
    assert "/docs" not in paths
    assert "/openapi.json" not in paths


# ── healthz ────────────────────────────────────────────────────────
async def test_healthz_is_ok_when_database_answers(wired_app) -> None:
    client, _, _ = wired_app
    response = await client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_healthz_is_503_while_starting() -> None:
    app = build_app(_settings())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/healthz")
    assert response.status_code == 503
    assert response.json() == {"status": "starting"}


async def test_healthz_is_503_when_database_is_gone(wired_app, tmp_path) -> None:
    """Контейнер должен падать в unhealthy, пока БД не отвечает."""
    client, app, _ = wired_app
    broken = create_engine(f"sqlite+aiosqlite:///{tmp_path / 'нет-такой-папки' / 'x.db'}")
    app.state.runtime.engine = broken
    try:
        response = await client.get("/healthz")
    finally:
        await broken.dispose()
    assert response.status_code == 503
    assert response.json() == {"status": "db_unavailable"}


# ── настройки ──────────────────────────────────────────────────────
def test_polling_is_the_default_mode() -> None:
    settings = Settings(_env_file=None, bot_token=TOKEN)  # type: ignore[call-arg]
    assert settings.webhook_enabled is False


def test_webhook_url_must_be_https() -> None:
    with pytest.raises(ValidationError, match="https"):
        _settings(webhook_url="http://bot.example.com")


def test_webhook_path_must_start_with_slash() -> None:
    with pytest.raises(ValidationError, match="слэш"):
        _settings(webhook_path="telegram/webhook")


def test_webhook_endpoint_has_no_double_slash() -> None:
    settings = _settings(webhook_url="https://bot.example.com/", webhook_path="/hook/")
    assert settings.webhook_endpoint == "https://bot.example.com/hook"


def test_serve_refuses_to_start_without_webhook_url() -> None:
    from socialscore.web.runner import serve

    with pytest.raises(RuntimeError, match="WEBHOOK_URL"):
        serve(Settings(_env_file=None, bot_token=TOKEN))  # type: ignore[call-arg]


# ── админ-команда ──────────────────────────────────────────────────
def _message(user_id: int) -> Message:
    from aiogram.types import Chat
    from aiogram.types import User as TgUser

    return Message(
        message_id=1,
        date=datetime.now(UTC),
        chat=Chat(id=user_id, type="private"),
        from_user=TgUser(id=user_id, is_bot=False, first_name="Т"),
        text="/stats",
    )


async def test_admin_filter_lets_listed_ids_through() -> None:
    settings = _settings(bot_admin_ids=[111, 222])
    assert await IsAdmin()(_message(111), settings=settings) is True
    assert await IsAdmin()(_message(999), settings=settings) is False


async def test_admin_filter_blocks_everyone_when_list_is_empty() -> None:
    """Пустой BOT_ADMIN_IDS не должен открывать команду всем подряд."""
    settings = _settings()
    assert settings.bot_admin_ids == []
    assert await IsAdmin()(_message(111), settings=settings) is False


def test_admin_ids_parse_from_comma_separated_env() -> None:
    assert _settings(bot_admin_ids="111, 222,333").bot_admin_ids == [111, 222, 333]


def test_stats_command_is_registered(wired_dispatcher) -> None:
    dp = wired_dispatcher[0]
    names = {
        router.name for router in dp.sub_routers if router.name == "admin"
    }
    assert names == {"admin"}


def test_stats_is_not_in_the_public_command_menu() -> None:
    from socialscore.bot.main import COMMANDS

    assert all(command != "stats" for command, _ in COMMANDS)


async def test_admin_stats_counts_real_rows(session: AsyncSession) -> None:
    now = utcnow()
    owner = User(telegram_id=1, username="owner", last_seen_at=now)
    stale = User(telegram_id=2, username="stale", last_seen_at=now - timedelta(days=5))
    blocked = User(telegram_id=3, username="gone", is_blocked=True)
    session.add_all([owner, stale, blocked])
    await session.flush()

    live = ConnectedAccount(
        user_id=owner.id,
        platform=Platform.TELEGRAM,
        external_id="-100111",
        title="Живой",
    )
    dead = ConnectedAccount(
        user_id=owner.id,
        platform=Platform.TELEGRAM,
        external_id="-100222",
        title="Отключённый",
        is_active=False,
    )
    session.add_all([live, dead])
    await session.flush()

    session.add_all(
        [
            ChannelSnapshot(account_id=live.id, taken_at=now, subscribers=10),
            ChannelSnapshot(
                account_id=live.id, taken_at=now - timedelta(days=3), subscribers=8
            ),
        ]
    )
    session.add(
        Subscription(
            user_id=owner.id, plan=Plan.PRO, status=SubscriptionStatus.ACTIVE
        )
    )
    session.add(
        Notification(
            user_id=owner.id,
            kind=NotificationKind.GROWTH_SPIKE,
            sent_at=now - timedelta(hours=2),
        )
    )
    await session.flush()

    stats = await AdminService(session).collect(now=now)
    assert stats.users == 3
    assert stats.users_active_24h == 1
    assert stats.users_blocked == 1
    assert stats.channels == 2
    assert stats.channels_active == 1
    assert stats.snapshots == 2
    assert stats.snapshots_24h == 1
    assert stats.pro_subscriptions == 1
    assert stats.alerts_24h == 1
    assert stats.oldest_snapshot_at is not None


async def test_admin_card_shows_no_personal_data(session: AsyncSession) -> None:
    """Владелец бота видит счётчики, а не чужие каналы и имена."""
    owner = User(telegram_id=1, username="secret_person", last_seen_at=utcnow())
    session.add(owner)
    await session.flush()
    session.add(
        ConnectedAccount(
            user_id=owner.id,
            platform=Platform.TELEGRAM,
            external_id="-100333",
            username="secret_channel",
            title="Очень секретный канал",
        )
    )
    await session.flush()

    card = admin_card(await AdminService(session).collect(), TR)
    assert "secret_person" not in card
    assert "secret_channel" not in card
    assert "Очень секретный канал" not in card
    assert "-100333" not in card


async def test_admin_card_has_no_untranslated_keys(session: AsyncSession) -> None:
    card = admin_card(await AdminService(session).collect(), TR)
    assert "admin." not in card
    assert "{" not in card


# ── страховка: настройка без эффекта — это ложное обещание ──────────
def test_every_setting_is_read_somewhere() -> None:
    """Каждое поле Settings обязано где-то читаться.

    Иначе в .env.example и README появляется ручка, которая ничего не
    крутит, — а это такое же пустое обещание, как кнопка без действия.
    """
    import pathlib

    root = pathlib.Path(__file__).resolve().parent.parent / "socialscore"
    sources = {
        path: path.read_text(encoding="utf-8")
        for path in root.rglob("*.py")
        if "__pycache__" not in path.parts
    }
    unused: list[str] = []
    for name in Settings.model_fields:
        # Точка перед именем отсекает саму декларацию поля в settings.py.
        if not any(f".{name}" in text for text in sources.values()):
            unused.append(name)
    assert not unused, f"настройки объявлены, но нигде не читаются: {unused}"


def test_documentation_invents_no_settings() -> None:
    """Обратная проверка: переменная из документации обязана существовать.

    Опечатка в README стоит читателю вечера: он добросовестно впишет
    в .env строку, которая ничего не делает, и будет искать ошибку
    где угодно, только не в инструкции.
    """
    import pathlib
    import re

    project = pathlib.Path(__file__).resolve().parent.parent
    known = {name.upper() for name in Settings.model_fields}
    # Переменные самого compose — не настройки бота, а параметры сборки.
    known |= set(
        re.findall(
            r"\$\{([A-Z][A-Z0-9_]*)",
            (project / "docker-compose.yml").read_text(encoding="utf-8"),
        )
    )

    invented: list[str] = []
    for name in ("README.md", ".env.example", "docs/screens/README.md"):
        path = project / name
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for var in sorted(set(re.findall(r"^\s*#?\s*([A-Z][A-Z0-9_]{2,})=", text, re.M))):
            if var not in known:
                invented.append(f"{name}: {var}")
    assert not invented, "в документации есть несуществующие переменные: " + "; ".join(
        invented
    )


# ── ключ шифрования ────────────────────────────────────────────────
def test_broken_secret_key_fails_loudly() -> None:
    """Кривой ключ должен ронять старт, а не всплывать через три месяца."""
    from socialscore.bot.main import check_secret_key
    from socialscore.core.errors import ConfigurationError

    with pytest.raises(ConfigurationError, match="SECRET_ENCRYPTION_KEY"):
        check_secret_key(_settings(secret_encryption_key="не-ключ"))


def test_trailing_cr_does_not_change_the_secret_key() -> None:
    """На Windows к ключу в .env легко прилипает \r.

    Проверено: base64 его игнорирует, ключ остаётся тем же, и старые
    данные читаются. Фиксируем это тестом, чтобы не обещать в README
    беду, которой нет, и не словить её молча, если поведение изменится.
    """
    from cryptography.fernet import Fernet

    from socialscore.bot.main import check_secret_key
    from socialscore.core.security import SecretBox

    good = Fernet.generate_key().decode()
    check_secret_key(_settings(secret_encryption_key=good))
    check_secret_key(_settings(secret_encryption_key=good + "\r"))

    encrypted = SecretBox(good).encrypt("данные")
    assert SecretBox(good + "\r").decrypt(encrypted) == "данные"


def test_empty_secret_key_does_not_block_telegram_mode() -> None:
    """Телеграм-часть ключа не требует, поэтому пустой — не ошибка."""
    from socialscore.bot.main import check_secret_key

    check_secret_key(_settings(secret_encryption_key=""))


def test_env_file_with_windows_line_endings_parses(tmp_path) -> None:
    """Инструкция для Windows обещает, что CRLF в .env не ломает настройки."""
    env = tmp_path / ".env"
    env.write_bytes(
        b"BOT_TOKEN=5000000:AAHtest\r\n"
        b"POSTGRES_PASSWORD=secret\r\n"
        b"SNAPSHOT_INTERVAL_MINUTES=30\r\n"
        b"BOT_ADMIN_IDS=111,222\r\n"
    )
    loaded = Settings(_env_file=str(env))  # type: ignore[call-arg]
    assert loaded.bot_token.get_secret_value() == "5000000:AAHtest"
    assert loaded.postgres_password.get_secret_value() == "secret"
    assert loaded.snapshot_interval_minutes == 30
    assert loaded.bot_admin_ids == [111, 222]


def test_entrypoint_picks_polling_by_default(monkeypatch) -> None:
    """`python -m socialscore` без WEBHOOK_URL обязан идти в long polling."""
    import socialscore.__main__ as entry
    import socialscore.bot.main as bot_main
    import socialscore.web.runner as web_runner

    called: list[str] = []
    monkeypatch.setattr(bot_main, "main", lambda: called.append("polling"))
    monkeypatch.setattr(web_runner, "serve", lambda *a, **k: called.append("webhook"))
    monkeypatch.setattr(
        entry, "get_settings", lambda: Settings(_env_file=None, bot_token=TOKEN)
    )

    entry.main()
    assert called == ["polling"]


def test_entrypoint_picks_webhook_when_url_is_set(monkeypatch) -> None:
    import socialscore.__main__ as entry
    import socialscore.bot.main as bot_main
    import socialscore.web.runner as web_runner

    called: list[str] = []
    monkeypatch.setattr(bot_main, "main", lambda: called.append("polling"))
    monkeypatch.setattr(web_runner, "serve", lambda *a, **k: called.append("webhook"))
    monkeypatch.setattr(entry, "get_settings", _settings)

    entry.main()
    assert called == ["webhook"]


def test_dispatcher_is_built_with_settings() -> None:
    """Фильтры проверяются ДО inner-middleware, поэтому настройки обязаны
    лежать в ``workflow_data`` диспетчера — иначе `/stats` упадёт прямо в
    фильтре, а не просто откажет.

    Проверяется по исходнику: ``build_runtime`` нельзя вызвать в тестах,
    роутеры aiogram объявлены на уровне модулей и привязываются однажды.
    """
    import ast
    import pathlib

    source = (
        pathlib.Path(__file__).resolve().parent.parent / "socialscore/bot/main.py"
    ).read_text(encoding="utf-8")
    calls = [
        node
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Dispatcher"
    ]
    assert len(calls) == 1, "ожидался ровно один Dispatcher(...)"
    assert "settings" in {kw.arg for kw in calls[0].keywords}


# ── учёт заблокировавших ───────────────────────────────────────────
async def test_blocked_counter_is_not_always_zero(session: AsyncSession) -> None:
    """Счётчик «заблокировали бота» обязан кем-то выставляться.

    Колонка без единого места записи давала бы в сводке вечный ноль —
    то есть красивое, но выдуманное число.
    """
    from socialscore.db.repositories import UserRepository

    users = UserRepository(session)
    owner = User(telegram_id=1, username="who")
    session.add(owner)
    await session.flush()

    assert await users.set_blocked(owner, True) is True
    assert owner.is_blocked is True
    # Повторное событие ничего не меняет и сообщает об этом.
    assert await users.set_blocked(owner, True) is False

    stats = await AdminService(session).collect()
    assert stats.users_blocked == 1


async def test_writing_to_the_bot_clears_the_block_flag(session: AsyncSession) -> None:
    from socialscore.db.repositories import UserRepository

    users = UserRepository(session)
    owner = User(telegram_id=42, username="back", is_blocked=True)
    session.add(owner)
    await session.flush()

    again, created = await users.get_or_create(42, username="back")
    assert created is False
    assert again.is_blocked is False


async def test_block_event_is_handled(wired_dispatcher, tmp_path) -> None:
    """Апдейт my_chat_member из личного чата переключает флаг."""
    from aiogram.types import Chat, ChatMemberBanned, ChatMemberMember, ChatMemberUpdated
    from aiogram.types import User as TgUser

    from socialscore.bot.handlers.collectors import user_block_state_changed
    from socialscore.db.repositories import UserRepository
    from socialscore.db.session import create_engine, create_session_factory

    engine = create_engine(f"sqlite+aiosqlite:///{tmp_path / 'block.sqlite3'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    tg = TgUser(id=900, is_bot=False, first_name="Ушёл")
    chat = Chat(id=900, type="private")
    bot_user = TgUser(id=1, is_bot=True, first_name="SocialScore")

    def event(status: str) -> ChatMemberUpdated:
        member = (
            ChatMemberBanned(user=bot_user, until_date=datetime.now(UTC))
            if status == "kicked"
            else ChatMemberMember(user=bot_user)
        )
        return ChatMemberUpdated(
            chat=chat,
            from_user=tg,
            date=datetime.now(UTC),
            old_chat_member=ChatMemberMember(user=bot_user),
            new_chat_member=member,
        )

    try:
        async with factory() as db:
            db.add(User(telegram_id=900, username="left"))
            await db.commit()

        async with factory() as db:
            await user_block_state_changed(event("kicked"), db)
            await db.commit()
        async with factory() as db:
            owner = await UserRepository(db).get_by_telegram_id(900)
            assert owner.is_blocked is True

        async with factory() as db:
            await user_block_state_changed(event("member"), db)
            await db.commit()
        async with factory() as db:
            owner = await UserRepository(db).get_by_telegram_id(900)
            assert owner.is_blocked is False
    finally:
        await engine.dispose()


# ── старт при недоступной сети ─────────────────────────────────────
class _FlakyBot:
    """Притворяется ботом: первые N вызовов падают по сети, потом успех."""

    def __init__(self, failures: int, *, unauthorized: bool = False) -> None:
        self.failures = failures
        self.unauthorized = unauthorized
        self.calls = 0

    async def get_me(self):
        from aiogram.exceptions import TelegramNetworkError, TelegramUnauthorizedError
        from aiogram.types import User as TgUser

        self.calls += 1
        if self.unauthorized:
            raise TelegramUnauthorizedError(method=None, message="Unauthorized")
        if self.calls <= self.failures:
            raise TelegramNetworkError(method=None, message="DNS не отвечает")
        return TgUser(id=1, is_bot=True, first_name="SocialScore", username="ss_bot")


async def test_startup_survives_a_temporary_network_outage(monkeypatch) -> None:
    """Контейнер часто стартует раньше сети — это не повод падать."""
    import socialscore.bot.main as bot_main

    monkeypatch.setattr(bot_main.asyncio, "sleep", _no_wait)
    bot = _FlakyBot(failures=3)
    assert await bot_main.greet(bot) is not None  # type: ignore[arg-type]
    assert bot.calls == 4


async def test_startup_gives_up_after_the_last_attempt(monkeypatch) -> None:
    import socialscore.bot.main as bot_main

    monkeypatch.setattr(bot_main.asyncio, "sleep", _no_wait)
    bot = _FlakyBot(failures=99)
    assert await bot_main.greet(bot, attempts=3) is None  # type: ignore[arg-type]
    assert bot.calls == 3


async def test_rejected_token_is_not_retried(monkeypatch) -> None:
    """Неверный токен сам не починится: повторять его — только мусорить в лог."""
    import socialscore.bot.main as bot_main

    monkeypatch.setattr(bot_main.asyncio, "sleep", _no_wait)
    bot = _FlakyBot(failures=0, unauthorized=True)
    assert await bot_main.greet(bot) is None  # type: ignore[arg-type]
    assert bot.calls == 1


async def _no_wait(_seconds: float) -> None:
    return None


# ── код выхода ─────────────────────────────────────────────────────
def test_failed_start_exits_with_a_nonzero_code(monkeypatch) -> None:
    """Не сумев стартовать, процесс обязан сказать об этом кодом выхода.

    В режиме long polling нет ни /healthz, ни другого способа сообщить
    наружу, что бот не работает. Если выйти с нулём, systemd с
    ``Restart=on-failure`` сочтёт запуск удачным и после моргнувшей
    сети просто не поднимет бота.
    """
    import socialscore.bot.main as bot_main

    async def _never_started() -> bool:
        return False

    monkeypatch.setattr(bot_main, "run", _never_started)
    with pytest.raises(SystemExit) as exc:
        bot_main.main()
    assert exc.value.code == 1


def test_normal_shutdown_exits_with_zero(monkeypatch) -> None:
    """Ctrl+C и штатная остановка — не авария."""
    import socialscore.bot.main as bot_main

    async def _worked() -> bool:
        return True

    monkeypatch.setattr(bot_main, "run", _worked)
    bot_main.main()  # не бросает SystemExit

    async def _interrupted() -> bool:
        raise KeyboardInterrupt

    monkeypatch.setattr(bot_main, "run", _interrupted)
    bot_main.main()
