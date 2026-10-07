# Текущее состояние

**Обновлено:** 2026-10-08

Файл перезаписывается, а не дописывается: здесь только то, что актуально сейчас.
История — в git и `docs/decisions/`, этапы — в `docs/roadmap.md`.

## Где мы

Этапы 0–3 закрыты. Идёт этап 4 «Транспорт и развёртывание»: первый транспорт — HTTP
API для операторов (ADR-0044, ADR-0046), развёртывание — существующий Compose на
сервере с контейнером PostgreSQL (ADR-0045).

## В работе

- HTTP API операторов и CLI для cron (ADR-0046) — пакет `base_of_wellness_api`,
  ветка `feat/operator-api`, ждёт PR.

## Следующее

1. Выкатка в Compose на сервере: образ с API, контейнер `postgres`, миграции перед
   запуском, маршрут `/api/` в nginx, cron для `generate-slots` и `mark-overdue`,
   заведение операторов и токенов, резервное копирование тома `postgres` (ADR-0045).
   Обновить `docs/operations.md`.

## Ждёт решения владельца

- База часовых поясов. `zoneinfo` берёт её из системы или из пакета `tzdata`. На
  Windows её нет: `BOW_TIMEZONE` не разбирается без `tzdata`. Есть ли она в образе
  `python:3.12-slim` — не проверено (`docker run --rm python:3.12-slim python -c
  "import zoneinfo; zoneinfo.ZoneInfo('Europe/Moscow')"`). Варианты: зависимость
  `tzdata` или пакет `tzdata` в образе.
- Тесты API (нужен `httpx` в группе `dev`) — по требованию владельца.
