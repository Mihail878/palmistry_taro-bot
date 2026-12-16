.PHONY: help install run test migrate revision up down logs fmt

help:
	@echo "install  — поставить зависимости в текущее окружение"
	@echo "run      — запустить бота локально"
	@echo "test     — прогнать тесты"
	@echo "migrate  — применить миграции"
	@echo "revision — создать миграцию (m=\"описание\")"
	@echo "up       — поднять весь стек в Docker"
	@echo "down     — остановить стек"
	@echo "logs     — логи бота"

install:
	pip install -r requirements-dev.txt

run:
	python -m socialscore

test:
	pytest -q

migrate:
	alembic upgrade head

revision:
	alembic revision --autogenerate -m "$(m)"

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f bot
