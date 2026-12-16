"""Расширенная статистика канала: что нужно, чтобы она появилась.

Почему этого модуля нет в рабочем виде
──────────────────────────────────────
Просмотры постов, пересылки и графики из раздела «Статистика» в приложении
Telegram отдаёт **не** через Bot API. В объекте ``Message`` у Bot API нет
поля с просмотрами, а метода вроде ``getMessageViews`` не существует.
Эти данные лежат в MTProto-методе ``stats.getBroadcastStats`` и доступны
клиентским библиотекам — TDLib и аналогам, — которые работают от имени
пользователя-администратора канала, а не от имени бота.

Законный способ получить их
───────────────────────────
1. Владелец канала создаёт приложение на https://my.telegram.org
   и получает ``api_id`` / ``api_hash``.
2. Поднимается отдельный сервис на TDLib, авторизованный как
   пользователь-администратор канала (официальная библиотека Telegram).
3. Сервис вызывает ``getChatStatistics`` / ``stats.getBroadcastStats``
   и отдаёт SocialScore готовые ряды.

Что мы НЕ делаем
────────────────
* не просим у пользователя пароль, код из SMS или 2FA-пароль;
* не парсим веб-версию и не обходим авторизацию;
* не подставляем вместо просмотров придуманные числа.

До подключения такого сервиса все методы ниже честно бросают
``ProviderUnavailable``, а интерфейс показывает «нет данных» с причиной.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from socialscore.core.errors import ProviderUnavailable

PROVIDER_NAME = "tdlib"


@dataclass(frozen=True, slots=True)
class ViewsPoint:
    at: datetime
    views: int


class TdlibStatsProvider:
    """Заглушка-контракт для будущего TDLib-сервиса.

    Класс существует, чтобы остальной код уже сейчас был написан
    под реальный источник и не переписывался при его появлении.
    """

    available = False

    async def fetch_post_views(self, chat_id: int, message_ids: list[int]) -> dict[int, int]:
        raise ProviderUnavailable(PROVIDER_NAME, "note.views_unavailable")

    async def fetch_post_forwards(
        self, chat_id: int, message_ids: list[int]
    ) -> dict[int, int]:
        raise ProviderUnavailable(PROVIDER_NAME, "note.forwards_unavailable")

    async def fetch_views_series(self, chat_id: int, *, days: int) -> list[ViewsPoint]:
        raise ProviderUnavailable(PROVIDER_NAME, "note.views_unavailable")
