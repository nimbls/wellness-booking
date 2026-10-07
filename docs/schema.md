# Схема БД — черновик на согласование

**Статус:** черновик, ждёт согласования владельца (этап 3, `docs/roadmap.md`).
После «ок» решения по разделу «На решение» уходят в ADR, файл становится описанием
схемы, а код моделей и первая миграция Alembic пишутся по нему.

Источник полей — `docs/domain/entities.md`; новых полей черновик не вводит, кроме
вынесенного в «На решение». Типы и драйвер — ADR-0040.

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
| `operators` | `full_name text NOT NULL`, `phone text NULL`, `is_active boolean NOT NULL DEFAULT true`; `CHECK` формата телефона |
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

`schedule_rule_id` (FK, NULL), `room_id`, `specialist_id`, `service_id` (FK, NOT NULL),
`starts_at`, `ends_at timestamptz NOT NULL`, `capacity integer NOT NULL`,
`status text NOT NULL`.

- `CHECK (status IN ('active', 'cancelled'))`, `CHECK (starts_at < ends_at)`,
  `CHECK (capacity >= 1)`.
- Индексы: `starts_at`; `(schedule_rule_id, starts_at)` — `list_generated`.
- Ключ «правило + местная дата» (ADR-0030) — см. «На решение», п. 1.

### inquiries

`client_id` (FK, NOT NULL), `specialist_id`, `room_id`, `service_id` (FK, NULL),
`comment text NULL`, `status text NOT NULL`.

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

- Индекс `booking_id`; уникальность — «На решение», п. 2.

### rejections

`kind text NOT NULL`, `inquiry_id`, `booking_id` (FK, NULL), `reason text NOT NULL`,
`created_by_operator_id` (FK, NOT NULL).

- `CHECK (kind IN ('inquiry_rejected', 'no_show'))`.
- `CHECK ((kind = 'inquiry_rejected' AND inquiry_id IS NOT NULL AND booking_id IS NULL)
  OR (kind = 'no_show' AND booking_id IS NOT NULL AND inquiry_id IS NULL))` — ровно
  одна ссылка по виду (ADR-0005).
- Индексы `inquiry_id`, `booking_id`; уникальность — «На решение», п. 2.

## Не в БД

- Итог брони, оплаченное и статус оплаты — считаются (ADR-0011, ADR-0012).
- Переходы статусов — домен; БД проверяет только допустимые значения.
- Строка подключения — параметр точки сборки, не читается модулем.

## На решение

1. **Ключ «правило + местная дата» у слотов** (ADR-0030). Местная дата зависит от
   пояса центра, который в БД неизвестен.
   - (а) Колонка `slots.local_date date NULL` (заполнена у слотов правил) и
     `UNIQUE (schedule_rule_id, local_date)`. Новое поле — ADR и `entities.md`.
     **Рекомендую**: гарантия БД при конкурентной генерации, пояс в схеме не зашит.
   - (б) Индекс по выражению `(schedule_rule_id, (starts_at AT TIME ZONE
     'Europe/Moscow')::date)` — пояс зашит в миграцию, смена пояса — новая миграция.
   - (в) Без гарантии БД: генерация запускается одним планировщиком.
2. **Одно посещение / один отказ на бронь, один отказ на заявку.** Сейчас дубли
   исключает только переход статуса под блокировкой.
   - (а) `UNIQUE (booking_id) WHERE deleted_at IS NULL` в `visits` и
     `rejections`, `UNIQUE (inquiry_id) WHERE deleted_at IS NULL` в `rejections`.
     **Рекомендую**: дешёвая страховка, правило вытекает из `lifecycle.md`.
   - (б) Не добавлять.
3. **Индекс времени у `slots`** для будущих выборок расписания — `starts_at` уже в
   черновике; составные индексы под запросы транспорта — на этапе 4, по факту
   запросов. Возражения — сюда.
