# Схема БД

**Статус:** согласована владельцем 2026-10-07 (этап 3, `docs/roadmap.md`).
Модели SQLAlchemy и миграции Alembic пишутся по этому файлу; расхождение схемы с ним —
сначала правка файла и ADR.

Источник полей — `docs/domain/entities.md`. Типы и драйвер — ADR-0040, уникальность —
ADR-0041.

## Общие соглашения

- Таблицы — snake_case во множественном числе (`clients`, `schedule_rules`, …).
- У каждой таблицы: `id uuid PRIMARY KEY` (генерируется приложением, ADR-0003),
  `created_at`, `updated_at timestamptz NOT NULL`, `deleted_at timestamptz NULL`
  (ADR-0016). `updated_at` проставляет домен (`touch`), триггеров нет.
- Строки — `text`; пустые необязательные поля — `NULL`.
- Перечисления — `text` + `CHECK (col IN (...))` (ADR-0040).
- Деньги — `bigint`, копейки (ADR-0004); счётчики (`capacity`) — `integer`,
  `weekday` — `smallint`.
- Внешние ключи — `ON DELETE RESTRICT`: физического удаления нет (ADR-0016).
- Индекс на каждом внешнем ключе, по которому ходят сценарии (ниже — «индексы»).
- Имена ограничений — через `naming_convention` SQLAlchemy (`pk_`, `fk_`, `uq_`,
  `ck_`, `ix_`), чтобы автогенерация Alembic давала стабильные имена.

## Таблицы

Ниже — только колонки сверх общих.

### clients

| Колонка | Тип | NULL |
|---|---|---|
| `full_name` | text | нет |
| `phone` | text | нет |
| `email` | text | да |
| `socials` | jsonb | нет, `'{}'` |
| `reason_for_visit`, `health_notes`, `internal_notes` | text | да |
| `anonymized_at` | timestamptz | да |

- `CHECK (phone ~ '^\+[0-9]{11,15}$')` — нормализованный вид (`domain/phone.py`).
- `UNIQUE (phone) WHERE deleted_at IS NULL AND anonymized_at IS NULL` — частичный
  уникальный индекс (ADR-0015, ADR-0016). Заглушка `+70000000000` у обезличенных под
  него не попадает (ADR-0028).

### specialists, operators, rooms, services

| Таблица | Колонки |
|---|---|
| `specialists` | `full_name text`, `phone text` (оба NOT NULL), `public_bio text NULL`; `CHECK` формата телефона |
| `operators` | `full_name text NOT NULL`, `phone text NULL`, `is_active boolean NOT NULL DEFAULT true`, `role text NOT NULL DEFAULT 'operator'` (ADR-0064); `CHECK` формата телефона и `role IN ('operator', 'owner')` |
| `rooms` | `name text NOT NULL`, `description text NULL` |
| `services` | `name text NOT NULL`, `description text NULL`, `price_amount bigint NOT NULL`, `CHECK (price_amount >= 0)` (ADR-0027) |

### specialist_services, room_specialists

`specialist_id`, `service_id` / `room_id`, `specialist_id` — `uuid NOT NULL`, FK.

- `UNIQUE (specialist_id, service_id) WHERE deleted_at IS NULL` и
  `UNIQUE (room_id, specialist_id) WHERE deleted_at IS NULL` (ADR-0031).

### schedule_rules

`room_id`, `specialist_id`, `service_id` (FK, NOT NULL), `weekday smallint`,
`start_time time`, `end_time time`, `capacity integer`, `valid_from date` — NOT NULL;
`valid_until date NULL`.

- `CHECK (weekday BETWEEN 0 AND 6)`, `CHECK (start_time < end_time)`,
  `CHECK (capacity >= 1)`, `CHECK (valid_until IS NULL OR valid_until >= valid_from)`.

### schedule_exceptions

`specialist_id`, `room_id` (FK, NULL), `date_from`, `date_to date NOT NULL`,
`reason text NULL`.

- `CHECK (specialist_id IS NOT NULL OR room_id IS NOT NULL)`,
  `CHECK (date_to >= date_from)`.
- Индекс `(date_from, date_to)` — `list_overlapping`.

### slots

`schedule_rule_id` (FK, NULL), `local_date date NULL`, `room_id`, `specialist_id`,
`service_id` (FK, NOT NULL), `starts_at`, `ends_at timestamptz NOT NULL`,
`capacity integer NOT NULL`, `status text NOT NULL`.

- `CHECK (status IN ('active', 'cancelled'))`, `CHECK (starts_at < ends_at)`,
  `CHECK (capacity >= 1)`.
- `CHECK ((schedule_rule_id IS NULL) = (local_date IS NULL))` (ADR-0041).
- `UNIQUE (schedule_rule_id, local_date)` — ключ «правило + местная дата» без условия
  по `deleted_at`: отменённый и удалённый слот тоже занимают дату (ADR-0030, ADR-0041).
- Индексы: `starts_at`; `local_date` — `list_generated`.

### inquiries

`client_id` (FK, NOT NULL), `specialist_id`, `room_id`, `service_id`,
`created_by_operator_id` (FK, NULL), `comment text NULL`, `status text NOT NULL`.

- `CHECK (status IN ('new', 'overdue', 'booked', 'rejected'))`.
- Индексы: `client_id`; `created_at WHERE status = 'new'` — `list_new_for_update`.

### bookings

`client_id`, `slot_id`, `created_by_operator_id` (FK, NOT NULL), `inquiry_id`,
`price_changed_by_operator_id` (FK, NULL), `price_amount bigint NOT NULL`,
`discount_type text NULL`, `discount_value bigint NULL`, `status text NOT NULL`,
`price_changed_at timestamptz NULL`.

- `CHECK (status IN ('active', 'needs_attention', 'cancelled_by_client', 'completed',
  'no_show'))`.
- `CHECK (price_amount >= 0)` (ADR-0027).
- `CHECK ((discount_type IS NULL) = (discount_value IS NULL))` (ADR-0012),
  `CHECK (discount_type IN ('amount', 'percent'))`, `CHECK (discount_value > 0)`,
  `CHECK (discount_type <> 'percent' OR discount_value <= 100)` (ADR-0027).
- `CHECK ((price_changed_by_operator_id IS NULL) = (price_changed_at IS NULL))`
  (ADR-0033).
- Индексы: `slot_id` — `count_occupying`, `list_for_update_by_slot`; `client_id`;
  `inquiry_id`.
- Перебронирование: `count_occupying` выполняется после `SELECT … FOR UPDATE` строки
  слота в той же транзакции (ADR-0032). Ограничением БД вместимость не проверяется.

### payments

`booking_id`, `operator_id` (FK, NOT NULL), `kind`, `stage`, `method text NOT NULL`,
`amount bigint NOT NULL`, `paid_at timestamptz NOT NULL`.

- `CHECK (kind IN ('payment', 'refund'))`, `CHECK (stage IN ('prepayment',
  'at_visit'))`, `CHECK (method IN ('cash', 'card', 'transfer'))`,
  `CHECK (amount > 0)` (ADR-0017).
- Индекс `booking_id`. Возврат ≤ оплаченного — проверка приложения под блокировкой
  брони, не ограничение БД.

### visits

`booking_id`, `marked_by_operator_id` (FK, NOT NULL).

- `UNIQUE (booking_id) WHERE deleted_at IS NULL` (ADR-0041).

### rejections

`kind text NOT NULL`, `inquiry_id`, `booking_id` (FK, NULL), `reason text NOT NULL`,
`created_by_operator_id` (FK, NOT NULL).

- `CHECK (kind IN ('inquiry_rejected', 'no_show'))`.
- `CHECK ((kind = 'inquiry_rejected' AND inquiry_id IS NOT NULL AND booking_id IS NULL)
  OR (kind = 'no_show' AND booking_id IS NOT NULL AND inquiry_id IS NULL))` — ровно
  одна ссылка по виду (ADR-0005).
- `UNIQUE (inquiry_id) WHERE deleted_at IS NULL` и
  `UNIQUE (booking_id) WHERE deleted_at IS NULL` (ADR-0041).

### access_log_entries

Журнал доступа операторов (ADR-0051). Исключение из общих соглашений: только `id` без
`created_at`, `updated_at` и `deleted_at`, записи не меняются, а через год удаляются
физически командой `purge-access-log`.

| Колонка | Тип | NULL |
|---|---|---|
| `at` | timestamptz | нет |
| `operator_id` | uuid, FK `operators` | нет |
| `method`, `path` | text | нет |
| `query` | text | да |
| `status_code` | smallint | нет |
| `ip`, `user_agent` | text | да |

- Индексы: `(at)` — для очистки, `(operator_id, at)` — разбор действий оператора.

### operator_tokens, operator_invitations

Токены и приглашения операторов (ADR-0063). Служебные записи транспорта: без
`updated_at` и `deleted_at`. Сами токен и код не хранятся — только SHA-256 в hex.

`operator_tokens`:

| Колонка | Тип | NULL |
|---|---|---|
| `operator_id` | uuid, FK `operators` | нет |
| `token_hash` | text, `UNIQUE` | нет |
| `created_at` | timestamptz | нет |
| `revoked_at` | timestamptz | да — токен действует |

- Индекс `(operator_id)` — отзыв и подсчёт токенов оператора.

`operator_invitations`:

| Колонка | Тип | NULL |
|---|---|---|
| `code_hash` | text, `UNIQUE` | нет |
| `created_at`, `expires_at` | timestamptz | нет |
| `accepted_at` | timestamptz | да — не принято |
| `operator_id` | uuid, FK `operators` | да — не принято |

- `CHECK (expires_at > created_at)`,
  `CHECK ((accepted_at IS NULL) = (operator_id IS NULL))`.

### call_links

Ссылки на видеозвонки (ADR-0065). Служебная запись транспорта, как `operator_tokens`:
без `updated_at` и `deleted_at`. Код ссылки не хранится — только SHA-256 в hex.

| Колонка | Тип | NULL |
|---|---|---|
| `created_by_operator_id` | uuid, FK `operators` | нет |
| `room` | text, `UNIQUE` — имя комнаты LiveKit | нет |
| `code_hash` | text, `UNIQUE` | нет |
| `created_at`, `expires_at` | timestamptz | нет |
| `started_at` | timestamptz | да — владелец ещё не входил |
| `ended_at` | timestamptz | да — не завершён |

- `CHECK (expires_at > created_at)`.
- Индексы: `(created_by_operator_id)` — список ссылок владельца; `(started_at) WHERE
  ended_at IS NULL` — поиск звонков, у которых вышло время.

## Не в БД

- Итог брони, оплаченное и статус оплаты — считаются (ADR-0011, ADR-0012).
- Переходы статусов — домен; БД проверяет только допустимые значения.
- Строка подключения — параметр точки сборки, не читается модулем.

## Не заводится до этапа 4

Составные индексы под выборки расписания и запросы транспорта — по факту запросов
первого адаптера (ADR-0041).
