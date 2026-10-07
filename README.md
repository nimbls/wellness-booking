# База здоровья — бэкенд

Модуль автоматизации потока клиентов центра здоровья: заявки, расписание, брони,
оплаты, посещения. Python, без привязки к фреймворку; транспорт (веб, телеграм-бот)
подключается снаружи.

## Запуск проверок

Нужен [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run pytest
uv run ruff check .
uv run ruff format .
uv run mypy .
```

Те же проверки выполняет CI на каждый push в `master` и pull request; там же миграции
применяются к PostgreSQL, сверяются с моделями и откатываются. Локально — с PostgreSQL
в Docker:

```
docker run -d --rm --name bow-pg -e POSTGRES_PASSWORD=postgres -p 5432:5432 postgres:17
uv run alembic -x url=postgresql+asyncpg://postgres:postgres@localhost:5432/postgres upgrade head
uv run alembic -x url=postgresql+asyncpg://postgres:postgres@localhost:5432/postgres check
```

Тесты адаптера БД (`tests/adapters/db/`) без переменной `DB_URL` пропускаются; с ней
они сами применяют миграции и после каждого теста очищают таблицы — нужна отдельная
БД, не рабочая:

```
DB_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/postgres uv run pytest
```

После клонирования один раз включи git-хуки репозитория — они запрещают прямой push
в `master`:

```
git config core.hooksPath .githooks
```

## Запуск API

Нужны PostgreSQL с применёнными миграциями и переменные окружения (ADR-0046):

```
BOW_DATABASE_URL=postgresql+asyncpg://user:password@host:5432/db
BOW_TIMEZONE=Europe/Moscow
BOW_OPERATOR_TOKENS=<токен>:<operator_id>,<токен>:<operator_id>
BOW_INQUIRY_PROCESSING_DAYS=<дни>    # только для mark-overdue
```

Токен — не короче 32 символов: `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
`operator_id` — запись в таблице `operators`.

```
uv run alembic -x url="$BOW_DATABASE_URL" upgrade head
uv run python -m base_of_wellness_api serve --host 0.0.0.0 --port 8000
uv run python -m base_of_wellness_api generate-slots --days 28
uv run python -m base_of_wellness_api mark-overdue
```

Эндпоинты — под `/api/v1`, описание — `/docs`. Запрос — с заголовком
`Authorization: Bearer <токен>`.

## Веб-интерфейс оператора

Каталог `frontend/`, нужен Node версии из `frontend/.nvmrc`. С запущенным `serve` на
порту 8000:

```
cd frontend
npm ci
npm run dev
```

Vite проксирует `/api` на `127.0.0.1:8000`. Вход — токеном оператора из
`BOW_OPERATOR_TOKENS`. Сборка статики — `npm run build`, результат в `frontend/dist/`.

## С чего начать

- `docs/status.md` — что сейчас в работе и что дальше.
- `docs/roadmap.md` — этапы.
- `AGENTS.md` — правила работы в репозитории (для людей и агентов).
- `docs/architecture.md`, `docs/domain/`, `docs/decisions/` — устройство и решения.
- `docs/operations.md` — сервер и всё, что вне репозитория.
