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

## С чего начать

- `docs/status.md` — что сейчас в работе и что дальше.
- `docs/roadmap.md` — этапы.
- `AGENTS.md` — правила работы в репозитории (для людей и агентов).
- `docs/architecture.md`, `docs/domain/`, `docs/decisions/` — устройство и решения.
- `docs/operations.md` — сервер и всё, что вне репозитория.
