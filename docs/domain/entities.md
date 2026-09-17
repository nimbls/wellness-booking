# Сущности

Единственный источник правды по полям. Поля, которых здесь нет, в коде не появляются.
У всех сущностей есть `id` (UUID, ADR-0003), `created_at`, `updated_at` и `deleted_at`
(мягкое удаление, ADR-0016) — в таблицах ниже они не повторяются.

Колонка «Статус»: `ok` — подтверждено, `ADR-N` — зафиксировано решением, `OQ-N` —
зависит от открытого вопроса.

## Client — клиент

| Поле | Тип | Обяз. | Описание | Статус |
|------|-----|-------|----------|--------|
| `full_name` | str | да | ФИО | ok |
| `phone` | str | да | телефон, уникален, хранится нормализованным | ADR-0015 |
| `email` | str | нет | электронная почта | ADR-0015 |
| `socials` | dict[str, str] | нет | `{"vk": "...", "inst": "..."}` | ok |
| `reason_for_visit` | str | нет | причина обращения | ADR-0014 |
| `health_notes` | str | нет | состояние здоровья, жалобы | ADR-0014 |
| `internal_notes` | str | нет | служебные пометки, клиенту не показываются | ADR-0014 |
| `anonymized_at` | datetime | нет | персональные данные затёрты по запросу клиента | ADR-0016 |

Телефон уникален среди клиентов без `deleted_at` и `anonymized_at` (ADR-0016).

## Specialist — специалист

| Поле | Тип | Обяз. | Описание | Статус |
|------|-----|-------|----------|--------|
| `full_name` | str | да | ФИО | ok |
| `phone` | str | да | телефон | ok |
| `public_bio` | str | нет | короткий продающий текст об услугах для клиентов | ADR-0014 |

## Operator — оператор

Сотрудник, обрабатывающий заявки и отмечающий явку. Аутентификация вне модуля:
транспорт передаёт `operator_id` уже проверенным (ADR-0010).

| Поле | Тип | Обяз. | Описание | Статус |
|------|-----|-------|----------|--------|
| `full_name` | str | да | ФИО | ADR-0010 |
| `phone` | str | нет | телефон | ADR-0010 |
| `is_active` | bool | да | работает ли сейчас | ADR-0010 |

## Hall — зал

| Поле | Тип | Обяз. | Описание | Статус |
|------|-----|-------|----------|--------|
| `name` | str | да | название | ok |
| `description` | str | нет | описание | ok |

## Service — услуга

| Поле | Тип | Обяз. | Описание | Статус |
|------|-----|-------|----------|--------|
| `name` | str | да | название | ok |
| `description` | str | нет | описание | ok |
| `price_amount` | int | да | цена в копейках | ADR-0004 |

## ScheduleRule — правило расписания

Шаблон: кто, где и по какой услуге принимает по дням недели. Источник для генерации
слотов.

| Поле | Тип | Обяз. | Описание | Статус |
|------|-----|-------|----------|--------|
| `hall_id` | FK Hall | да | | ADR-0002 |
| `specialist_id` | FK Specialist | да | | ADR-0002 |
| `service_id` | FK Service | да | | ADR-0006 |
| `weekday` | int 0–6 | да | день недели | ADR-0002 |
| `start_time` | time | да | начало занятия | ADR-0002 |
| `end_time` | time | да | окончание занятия | ADR-0002 |
| `capacity` | int | да | сколько человек за раз | ADR-0001 |
| `valid_from` | date | да | с какой даты правило действует | ADR-0002 |
| `valid_until` | date | нет | по какую дату действует | ADR-0002 |

## ScheduleException — исключение расписания

Отпуск, болезнь, разовая отмена. Слоты в затронутом периоде не генерируются.

| Поле | Тип | Обяз. | Описание | Статус |
|------|-----|-------|----------|--------|
| `specialist_id` | FK Specialist | нет | исключение по специалисту | ADR-0002 |
| `hall_id` | FK Hall | нет | исключение по залу | ADR-0002 |
| `date_from` | date | да | | ADR-0002 |
| `date_to` | date | да | | ADR-0002 |
| `reason` | str | нет | причина | ADR-0002 |

Заполнено хотя бы одно из `specialist_id` / `hall_id`.

## Slot — занятие

Конкретное занятие на дату. Материализуется из `ScheduleRule` либо заводится вручную.

| Поле | Тип | Обяз. | Описание | Статус |
|------|-----|-------|----------|--------|
| `schedule_rule_id` | FK ScheduleRule | нет | пусто у ручного слота | ADR-0002 |
| `hall_id` | FK Hall | да | | ADR-0001 |
| `specialist_id` | FK Specialist | да | | ADR-0001 |
| `service_id` | FK Service | да | | ADR-0006 |
| `starts_at` | datetime | да | | ADR-0001 |
| `ends_at` | datetime | да | | ADR-0001 |
| `capacity` | int | да | вместимость | ADR-0001 |
| `status` | enum | да | `active` \| `cancelled` | ADR-0007 |

## Inquiry — заявка

Клиент + опционально специалист, зал, услуга + комментарий.

| Поле | Тип | Обяз. | Описание | Статус |
|------|-----|-------|----------|--------|
| `client_id` | FK Client | да | | ok |
| `specialist_id` | FK Specialist | нет | | ok |
| `hall_id` | FK Hall | нет | | ok |
| `service_id` | FK Service | нет | | ok |
| `comment` | str | нет | комментарий клиента | ok |
| `status` | enum | да | `new` \| `overdue` \| `booked` \| `rejected` | ADR-0008 |

## Booking — бронь

Клиент записан на конкретное занятие. Зал, специалист, услуга и время берутся из слота.

| Поле | Тип | Обяз. | Описание | Статус |
|------|-----|-------|----------|--------|
| `client_id` | FK Client | да | | ok |
| `slot_id` | FK Slot | да | | ADR-0001 |
| `price_amount` | int | да | копейки; по умолчанию копия цены услуги слота, оператор может изменить | ADR-0004 |
| `discount_type` | enum | нет | `amount` \| `percent` | ADR-0012 |
| `discount_value` | int | нет | копейки при `amount`, проценты при `percent` | ADR-0012 |
| `status` | enum | да | `active` \| `needs_attention` \| `cancelled_by_client` \| `completed` \| `no_show` | ADR-0013 |
| `inquiry_id` | FK Inquiry | нет | пусто, если оператор записал клиента напрямую | ADR-0008 |
| `created_by_operator_id` | FK Operator | да | | ADR-0010 |
| `price_changed_by_operator_id` | FK Operator | нет | кто менял сумму вручную | ADR-0010 |
| `price_changed_at` | datetime | нет | | ADR-0010 |

Итоговая стоимость не хранится, считается как `price_amount` минус скидка (ADR-0012).

## Payment — платёж

| Поле | Тип | Обяз. | Описание | Статус |
|------|-----|-------|----------|--------|
| `booking_id` | FK Booking | да | | ADR-0011 |
| `kind` | enum | да | `payment` \| `refund` | ADR-0017 |
| `stage` | enum | да | `prepayment` \| `at_visit` | ADR-0011 |
| `method` | enum | да | `cash` \| `card` \| `transfer` | ADR-0017 |
| `amount` | int | да | сумма в копейках, всегда положительна | ADR-0017 |
| `paid_at` | datetime | да | когда получены деньги | ADR-0011 |
| `operator_id` | FK Operator | да | кто принял платёж | ADR-0011 |

Оплачено по брони = сумма записей `payment` минус сумма записей `refund` (ADR-0017).

## Visit — посещение

Состоявшаяся бронь.

| Поле | Тип | Обяз. | Описание | Статус |
|------|-----|-------|----------|--------|
| `booking_id` | FK Booking | да | | ok |
| `marked_by_operator_id` | FK Operator | да | кто отметил явку | ADR-0010 |

Сумм оплаты не хранит: платежи лежат в `Payment` (ADR-0011).

## Rejection — отказ

| Поле | Тип | Обяз. | Описание | Статус |
|------|-----|-------|----------|--------|
| `kind` | enum | да | `inquiry_rejected` \| `no_show` | ADR-0005 |
| `inquiry_id` | FK Inquiry | нет | заполнено при `inquiry_rejected` | ADR-0005 |
| `booking_id` | FK Booking | нет | заполнено при `no_show` | ADR-0005 |
| `reason` | str | да | текстовое описание причины | ok |
| `created_by_operator_id` | FK Operator | да | | ADR-0010 |

## Связующие таблицы

`SpecialistService` — какой специалист какие услуги оказывает: `specialist_id`,
`service_id`.

`HallSpecialist` — кто в каких залах работает: `hall_id`, `specialist_id`.
