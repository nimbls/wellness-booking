# Архитектура

Модуль на Python без привязки к фреймворку. Веб-интерфейс и телеграм-бот — это будущие
адаптеры транспорта, а не части модуля.

## Стек

Python 3.12+, uv, ruff, mypy, pytest (ADR-0024). PostgreSQL (ADR-0020),
SQLAlchemy 2.0 и Alembic в слое адаптеров (ADR-0021). Сценарии асинхронные (ADR-0022).

## Структура репозитория

```
pyproject.toml
src/base_of_wellness/     пакет модуля, src-layout
src/base_of_wellness_api/ HTTP API операторов и CLI — точка сборки (ADR-0046)
tests/                    зеркалит структуру пакета
frontend/                 веб-интерфейс оператора: React, Vite, Mantine (ADR-0049, ADR-0050)
```

Веб-интерфейс ходит только в HTTP API. Типы клиента — `frontend/src/api/schema.ts`,
генерируются из `frontend/openapi.json`, который выгружает команда `openapi`.

## Слои

```
src/base_of_wellness/
  domain/       сущности и инварианты, синхронный код. Импорты: только stdlib.
  application/  сценарии (создать заявку, подтвердить бронь), async. Импорты: domain + ports.
  ports/        Protocol-интерфейсы репозиториев, единицы работы и внешних сервисов.
  adapters/     реализации портов (БД, уведомления). Знают про ports, не наоборот.
```

Сейчас реализованы `domain/`, `ports/`, `application/` (создание заявки, запись на
слот, отмена брони клиентом, изменение суммы и скидки брони, отметка явки, отметка
неявки, отказ по заявке, генерация слотов, ручной слот, отмена слота, простановка
`overdue`, приём платежа и возврат, обезличивание клиента; управление справочниками,
связями, правилами и исключениями расписания, вместимость слота — ADR-0053; чтение для
операторов:
справочники, слоты со счётчиками броней, слот с бронями, бронь с платежами, заявки,
клиент и его брони, алерты — ADR-0048), хранилище в памяти
`adapters/memory.py` (ADR-0032, ADR-0039) и адаптер PostgreSQL `adapters/db/`
(ADR-0042).

Зависимости направлены внутрь: `adapters` → `ports` → `application` → `domain`.

## Запрещено

- Импорт `fastapi`, `aiogram` где-либо в модуле.
- Импорт `sqlalchemy` вне `adapters/`.
- Возврат ORM-объектов из репозиториев наружу — наружу отдаются доменные объекты.
- Обращение к БД и любой ввод-вывод в `domain/`.
- Чтение конфигурации и переменных окружения где-либо, кроме точки сборки приложения.

## Схема БД

Согласованная схема — `docs/schema.md` (ADR-0040, ADR-0041). Адаптер — `adapters/db/`
(ADR-0042):

```
adapters/db/
  tables.py        модели SQLAlchemy по schema.md, naming_convention
  repositories.py  репозитории портов: запросы Core, доменные объекты наружу
  unit_of_work.py  SqlUnitOfWork(async_sessionmaker)
  access_log.py    журнал доступа операторов, своя транзакция (ADR-0051)
  operator_access.py  токены и приглашения операторов, своя транзакция (ADR-0063)
  call_links.py    ссылки на видеозвонки, своя транзакция (ADR-0065)
  migrations/      Alembic; alembic.ini — в корне репозитория
```

Точка сборки создаёт движок и фабрику сессий и передаёт фабрику в `SqlUnitOfWork`:

```python
engine = create_async_engine(url)
uow = SqlUnitOfWork(async_sessionmaker(engine, expire_on_commit=False))
```

Миграции: `uv run alembic -x url=postgresql+asyncpg://... upgrade head`.

Нарушение уникального индекса при гонке выходит из `SqlUnitOfWork` как `Conflict` из
`application/errors.py` (ADR-0043).

## Транзакции

Границей транзакции управляет сценарий в `application/` через порт единицы работы.
Репозитории транзакциями не управляют (ADR-0021).

## Точка подключения

Внешний проект собирает адаптеры и вызывает сценарии из `application/`, передавая
`operator_id` уже проверенным (ADR-0010). Никакой транспортной логики внутри модуля.

Первая точка сборки — пакет `base_of_wellness_api` (ADR-0044, ADR-0046). Ему можно
импортировать `fastapi`, `uvicorn` и `sqlalchemy` и читать окружение; модулю
`base_of_wellness` — по-прежнему нет.

```
base_of_wellness_api/
  config.py    переменные окружения BOW_*
  schemas.py   тела запросов и ответов (pydantic)
  app.py       create_app(uow_factory, operator_tokens, tz), create_app_from_env()
  __main__.py  python -m base_of_wellness_api serve | generate-slots | mark-overdue
```

`create_app` не знает про БД: ему передаётся фабрика единиц работы, новая единица — на
каждый запрос. `create_app_from_env` подставляет `SqlUnitOfWork`.

## Регулярные операции

Простановка `overdue` и генерация слотов — идемпотентные сценарии-команды. Планировщик
находится вне модуля (ADR-0023); cron вызывает их через CLI `base_of_wellness_api`
(ADR-0046).
