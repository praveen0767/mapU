# syntax=docker/dockerfile:1.7

FROM python:3.12-slim-bookworm AS builder

COPY --from=ghcr.io/astral-sh/uv:0.6.14 /uv /bin/uv

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY alembic.ini ./
COPY alembic ./alembic
COPY src ./src

RUN uv sync --frozen --no-dev --no-editable


FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH="/app/src" \
    MAPU_API_WORKERS=2 \
    MAPU_FORWARDED_ALLOW_IPS="127.0.0.1,172.16.0.0/12,10.0.0.0/8,192.168.0.0/16"

RUN groupadd --system --gid 10001 mapu \
    && useradd --system --uid 10001 --gid mapu --home-dir /app --shell /usr/sbin/nologin mapu

WORKDIR /app

COPY --from=builder --chown=mapu:mapu /app/.venv /app/.venv
COPY --from=builder --chown=mapu:mapu /app/src /app/src
COPY --from=builder --chown=mapu:mapu /app/alembic /app/alembic
COPY --from=builder --chown=mapu:mapu /app/alembic.ini /app/alembic.ini
COPY --chown=mapu:mapu docker-entrypoint.sh /app/docker-entrypoint.sh

RUN sed -i 's/\r$//' /app/docker-entrypoint.sh && chmod 550 /app/docker-entrypoint.sh

USER mapu

EXPOSE 8000

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=15s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"]

ENTRYPOINT ["/app/docker-entrypoint.sh"]
