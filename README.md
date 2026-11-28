# База здоровья — бэкенд

Модуль автоматизации потока клиентов центра здоровья: заявки, расписание, брони,
оплаты, посещения. Python, без привязки к фреймворку; транспорт (веб, телеграм-бот)
подключается снаружи.

> Публичная копия рабочего репозитория для портфолио. Адреса серверов, домен и
> отпечатки ключей заменены на примеры (`example.com`, `203.0.113.10`); сборка образа
> и выкатка в этой копии отключены.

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

После клонирования один раз включи git-хуки репозитория — они запрещают коммит и push
в `master`, force-push и удаление веток (в сессии Claude Code их включает хук
`SessionStart` из `.claude/settings.json`, см. `docs/environment.md`):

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
uv run python -m base_of_wellness_api purge-access-log
```

Эндпоинты — под `/api/v1`. Запрос — с заголовком `Authorization: Bearer <токен>`.
Описание API (`/docs`) открыто только с `serve --docs` — для разработки, не в работе
(ADR-0051).

Каждый запрос с токеном пишется в журнал доступа (`access_log_entries`), записи
старше года удаляет `purge-access-log`. За прокси настоящий IP берётся из заголовков
только от адресов из `FORWARDED_ALLOW_IPS` (переменная uvicorn, по умолчанию
`127.0.0.1`).

## Веб-интерфейс оператора

Каталог `frontend/`, нужен Node версии из `frontend/.nvmrc`. С запущенным `serve` на
порту 8000:

```
cd frontend
npm ci
npm run dev
```

Интерфейс открывается на `http://localhost:5173/app/` — под тем же путём, что на
сервере. Vite проксирует `/api` на `127.0.0.1:8000`. Вход — токеном оператора из
`BOW_OPERATOR_TOKENS`. Сборка статики — `npm run build`, результат в `frontend/dist/`.

## Выкатка

Образ собирает CI на каждый push в `master`, выкатка — кнопкой Actions → Deploy
(ADR-0054). Установка на сервер и откат — `deploy/README.md`.

## С чего начать

- `docs/status.md` — что сейчас в работе и что дальше.
- `docs/roadmap.md` — этапы.
- `AGENTS.md` — правила работы в репозитории (для людей и агентов).
- `docs/architecture.md`, `docs/domain/`, `docs/decisions/` — устройство и решения.
- `docs/operations.md` — сервер и всё, что вне репозитория.
