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

Те же проверки выполняет CI на каждый push в `master` и pull request.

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
