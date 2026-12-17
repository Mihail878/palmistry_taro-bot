"""Точка входа: ``python -m socialscore``.

Режим выбирается настройками, а не флагами: пустой ``WEBHOOK_URL`` — long
polling, заполненный — webhook на uvicorn. Так один и тот же образ работает
и на ноутбуке, и за reverse proxy.
"""

from __future__ import annotations

from socialscore.config import get_settings


def main() -> None:
    settings = get_settings()
    if settings.webhook_enabled:
        from socialscore.web.runner import serve

        serve(settings)
        return

    from socialscore.bot.main import main as run_polling

    run_polling()


if __name__ == "__main__":
    main()
