# Образ модуля для выкатки (ADR-0054): API операторов, миграции, команды для cron и
# собранная статика интерфейса в /srv/ui/app — её раздаёт nginx, а не API.

FROM node:24-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12.15 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH=/app/.venv/bin:$PATH
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY alembic.ini ./
COPY src ./src
RUN uv sync --locked --no-dev --no-editable
COPY --from=ui /ui/dist /srv/ui/app

RUN useradd --system --uid 10001 --no-create-home bow
USER bow
EXPOSE 8000
CMD ["python", "-m", "base_of_wellness_api", "serve", "--host", "0.0.0.0", "--port", "8000"]
