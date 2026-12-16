# syntax=docker/dockerfile:1

FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Matplotlib нужны системные библиотеки для растеризации шрифтов.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libfreetype6 \
        libpng16-16 \
        fonts-dejavu-core \
        curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY alembic.ini ./
COPY alembic ./alembic
COPY socialscore ./socialscore

# Бот не должен ходить под root.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /home/appuser/.config/matplotlib \
    && chown -R appuser:appuser /app /home/appuser
ENV MPLCONFIGDIR=/home/appuser/.config/matplotlib
USER appuser

CMD ["python", "-m", "socialscore"]
