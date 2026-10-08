# ADR-0050. Зависимости и проверки веб-интерфейса оператора

**Дата:** 2026-10-08
**Статус:** принято
**Уточняет:** ADR-0049
**Уточнение:** интерфейс открывается на `/app/` — ADR-0054

## Контекст

ADR-0049 выбрал React, TypeScript, Vite и Mantine и отложил остальные зависимости и шаги
CI до каркаса. Набор согласован владельцем 2026-10-08.

## Решение

- Пакетный менеджер — npm, версии фиксирует `frontend/package-lock.json`. Node — версия
  из `frontend/.nvmrc` (24).
- Зависимости приложения: Mantine (`core`, `hooks`, `dates` с `dayjs`, `form`,
  `notifications`), `@tabler/icons-react`, `react-router`, `@tanstack/react-query` —
  кэш ответов API и обновление после действий, `openapi-fetch` — типизированный клиент.
- Для разработки: `vite`, `@vitejs/plugin-react`, `typescript`, `openapi-typescript`,
  `eslint` с `typescript-eslint` и `eslint-plugin-react-hooks`, `postcss-preset-mantine`.
  TypeScript — 5.9: `typescript-eslint` и `openapi-typescript` не поддерживают 7.
- Контракт: команда `python -m base_of_wellness_api openapi` пишет схему в
  `frontend/openapi.json` без БД, `npm run gen:api` генерирует из неё
  `frontend/src/api/schema.ts`. Оба файла в репозитории.
- CI, задача `frontend`: выгрузка схемы, `npm ci`, генерация типов, проверка, что
  `openapi.json` и `schema.ts` не изменились, `lint`, `build` (в нём `tsc`).
- В разработке Vite проксирует `/api` на `127.0.0.1:8000`: CORS в API не нужен. В
  работе статику и API отдаёт один nginx под одним адресом (ADR-0045).
- Токен — в `localStorage`; ответ 401 на запрос с сохранённым токеном возвращает на
  экран входа.

## Альтернативы

- pnpm — отклонено: npm уже есть рядом с Node, выигрыш на одном пакете не нужен.
- Генерация типов только в CI, без файлов в репозитории — отклонено: изменение контракта
  должно быть видно в диффе PR.
- Только `fetch` и ручное состояние вместо `@tanstack/react-query` — отклонено: после
  оплаты, явки или отмены нужно обновлять календарь, карточку и значки согласованно.

## Последствия

- Изменение схем или эндпоинтов API требует `openapi` и `gen:api` в том же изменении,
  иначе CI падает.
- Сборка nginx должна отдавать `index.html` на любые пути интерфейса (маршруты на
  клиенте) — учесть при выкатке.
