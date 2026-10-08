from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, tzinfo
from uuid import UUID

from base_of_wellness import domain
from base_of_wellness.application.errors import NotFound
from base_of_wellness.application.slot import SlotSummary, summarize_slots
from base_of_wellness.domain import (
    InvalidSchedule,
    ScheduleException,
    ScheduleRule,
    Slot,
    SlotStatus,
    ensure_assignment_allowed,
    utcnow,
)
from base_of_wellness.ports import UnitOfWork


@dataclass(frozen=True, kw_only=True)
class ScheduleRuleChange:
    """Итог изменения правил расписания (ADR-0053).

    `ended` — правило, переставшее действовать с даты изменения; `rule` — новое правило;
    `created` — слоты нового правила до горизонта генерации; `deleted` — будущие слоты
    завершённого правила без броней; `kept` — его будущие активные слоты с бронями,
    которые оператор разбирает сам.
    """

    ended: ScheduleRule | None
    rule: ScheduleRule | None
    created: list[Slot]
    deleted: list[Slot]
    kept: list[SlotSummary]


@dataclass(frozen=True, kw_only=True)
class ScheduleExceptionChange:
    """Новое исключение и будущие активные слоты, которые оно задевает (ADR-0053)."""

    exception: ScheduleException
    affected: list[SlotSummary]


async def list_schedule_rules(uow: UnitOfWork) -> list[ScheduleRule]:
    """Оператор смотрит правила расписания, в том числе завершённые. Ничего не меняет."""
    async with uow:
        rules = await uow.schedule_rules.list()
    return sorted(rules, key=lambda rule: (rule.weekday, rule.start_time, rule.valid_from))


async def create_schedule_rule(
    uow: UnitOfWork,
    *,
    room_id: UUID,
    specialist_id: UUID,
    service_id: UUID,
    weekday: int,
    start_time: time,
    end_time: time,
    capacity: int,
    valid_from: date,
    valid_until: date | None = None,
    tz: tzinfo,
    now: datetime | None = None,
) -> ScheduleRuleChange:
    """Оператор заводит правило расписания. Слоты правила сразу создаются до текущего
    горизонта генерации, дальше их создаёт `generate_slots` (ADR-0053)."""
    now = now or utcnow()
    async with uow:
        rule = await _add_rule(
            uow,
            room_id=room_id,
            specialist_id=specialist_id,
            service_id=service_id,
            weekday=weekday,
            start_time=start_time,
            end_time=end_time,
            capacity=capacity,
            valid_from=valid_from,
            valid_until=valid_until,
            now=now,
        )
        created = await _generate_up_to_horizon(uow, rule=rule, tz=tz, now=now)
        await uow.commit()
    return ScheduleRuleChange(ended=None, rule=rule, created=created, deleted=[], kept=[])


async def end_schedule_rule(
    uow: UnitOfWork,
    *,
    rule_id: UUID,
    date_from: date,
    tz: tzinfo,
    now: datetime | None = None,
) -> ScheduleRuleChange:
    """Оператор завершает правило: с `date_from` оно не действует (ADR-0053).

    `date_from` — не раньше сегодняшней местной даты. Будущие слоты правила с этой даты
    без броней удаляются, с бронями — остаются и возвращаются оператору для разбора.
    """
    now = now or utcnow()
    async with uow:
        ended, deleted, kept = await _end_rule(
            uow, rule_id=rule_id, date_from=date_from, tz=tz, now=now
        )
        await uow.commit()
    return ScheduleRuleChange(ended=ended, rule=None, created=[], deleted=deleted, kept=kept)


async def replace_schedule_rule(
    uow: UnitOfWork,
    *,
    rule_id: UUID,
    date_from: date,
    room_id: UUID,
    specialist_id: UUID,
    service_id: UUID,
    weekday: int,
    start_time: time,
    end_time: time,
    capacity: int,
    valid_until: date | None = None,
    tz: tzinfo,
    now: datetime | None = None,
) -> ScheduleRuleChange:
    """Оператор меняет правило с `date_from`: старое завершается, как в
    `end_schedule_rule`, новое действует с `date_from` (ADR-0053).

    Правило не редактируется на месте: прошлые слоты остаются за старым правилом.
    """
    now = now or utcnow()
    async with uow:
        ended, deleted, kept = await _end_rule(
            uow, rule_id=rule_id, date_from=date_from, tz=tz, now=now
        )
        rule = await _add_rule(
            uow,
            room_id=room_id,
            specialist_id=specialist_id,
            service_id=service_id,
            weekday=weekday,
            start_time=start_time,
            end_time=end_time,
            capacity=capacity,
            valid_from=date_from,
            valid_until=valid_until,
            now=now,
        )
        created = await _generate_up_to_horizon(uow, rule=rule, tz=tz, now=now)
        await uow.commit()
    return ScheduleRuleChange(ended=ended, rule=rule, created=created, deleted=deleted, kept=kept)


async def list_schedule_exceptions(uow: UnitOfWork) -> list[ScheduleException]:
    """Оператор смотрит исключения расписания. Ничего не меняет."""
    async with uow:
        exceptions = await uow.schedule_exceptions.list()
    return sorted(exceptions, key=lambda exc: (exc.date_from, exc.date_to, exc.id))


async def create_schedule_exception(
    uow: UnitOfWork,
    *,
    date_from: date,
    date_to: date,
    specialist_id: UUID | None = None,
    room_id: UUID | None = None,
    reason: str | None = None,
    tz: tzinfo,
    now: datetime | None = None,
) -> ScheduleExceptionChange:
    """Оператор заводит исключение расписания: на его даты слоты больше не генерируются
    (ADR-0002). Уже созданные слоты не меняются (ADR-0030): сценарий возвращает будущие
    активные слоты в периоде, чтобы оператор отменил их явно (ADR-0053)."""
    now = now or utcnow()
    async with uow:
        if specialist_id is not None and await uow.specialists.get(specialist_id) is None:
            raise NotFound(f"Специалист {specialist_id} не найден")
        if room_id is not None and await uow.rooms.get(room_id) is None:
            raise NotFound(f"Зал {room_id} не найден")
        exception = ScheduleException(
            date_from=date_from,
            date_to=date_to,
            specialist_id=specialist_id,
            room_id=room_id,
            reason=reason,
            created_at=now,
            updated_at=now,
        )
        await uow.schedule_exceptions.add(exception)
        slots = [
            slot
            for slot in await uow.slots.list_starting_between(
                starts_from=datetime.combine(date_from, time(), tz),
                starts_before=datetime.combine(date_to + timedelta(days=1), time(), tz),
            )
            if slot.status is SlotStatus.ACTIVE
            and slot.starts_at > now
            and exception.blocks(
                day=slot.starts_at.astimezone(tz).date(),
                specialist_id=slot.specialist_id,
                room_id=slot.room_id,
            )
        ]
        bookings = await uow.bookings.list_by_slots({slot.id for slot in slots})
        await uow.commit()
    return ScheduleExceptionChange(
        exception=exception, affected=summarize_slots(slots, bookings, now=now)
    )


async def delete_schedule_exception(
    uow: UnitOfWork, *, exception_id: UUID, now: datetime | None = None
) -> None:
    """Оператор удаляет исключение. Слоты на его даты создаст следующая генерация, если
    их ещё нет (ADR-0030)."""
    now = now or utcnow()
    async with uow:
        exception = await uow.schedule_exceptions.get_for_update(exception_id)
        if exception is None:
            raise NotFound(f"Исключение расписания {exception_id} не найдено")
        exception.delete(now)
        await uow.schedule_exceptions.update(exception)
        await uow.commit()


async def _add_rule(
    uow: UnitOfWork,
    *,
    room_id: UUID,
    specialist_id: UUID,
    service_id: UUID,
    weekday: int,
    start_time: time,
    end_time: time,
    capacity: int,
    valid_from: date,
    valid_until: date | None,
    now: datetime,
) -> ScheduleRule:
    """Специалист правила должен оказывать услугу и работать в зале — та же проверка,
    что для ручного слота (ADR-0031)."""
    if await uow.rooms.get(room_id) is None:
        raise NotFound(f"Зал {room_id} не найден")
    if await uow.specialists.get(specialist_id) is None:
        raise NotFound(f"Специалист {specialist_id} не найден")
    if await uow.services.get(service_id) is None:
        raise NotFound(f"Услуга {service_id} не найдена")
    ensure_assignment_allowed(
        specialist_id=specialist_id,
        service_id=service_id,
        room_id=room_id,
        specialist_services=await uow.specialist_services.list(),
        room_specialists=await uow.room_specialists.list(),
    )
    rule = ScheduleRule(
        room_id=room_id,
        specialist_id=specialist_id,
        service_id=service_id,
        weekday=weekday,
        start_time=start_time,
        end_time=end_time,
        capacity=capacity,
        valid_from=valid_from,
        valid_until=valid_until,
        created_at=now,
        updated_at=now,
    )
    await uow.schedule_rules.add(rule)
    return rule


async def _end_rule(
    uow: UnitOfWork, *, rule_id: UUID, date_from: date, tz: tzinfo, now: datetime
) -> tuple[ScheduleRule, list[Slot], list[SlotSummary]]:
    """Правило, начинающее действовать не раньше `date_from`, удаляется целиком,
    иначе получает `valid_until` накануне `date_from`. Слоты, которые уже начались, не
    трогаются."""
    rule = await uow.schedule_rules.get_for_update(rule_id)
    if rule is None:
        raise NotFound(f"Правило расписания {rule_id} не найдено")
    if date_from < now.astimezone(tz).date():
        raise InvalidSchedule("Расписание меняется не раньше сегодняшней даты")
    if rule.valid_until is not None and rule.valid_until < date_from:
        raise InvalidSchedule(
            f"Правило {rule_id} действует только по {rule.valid_until.isoformat()}"
        )
    if date_from <= rule.valid_from:
        rule.delete(now)
    else:
        rule.valid_until = date_from - timedelta(days=1)
        rule.touch(now)
    await uow.schedule_rules.update(rule)

    slots = [
        slot
        for slot in await uow.slots.list_for_update_by_rule(rule_id, date_from=date_from)
        if slot.starts_at > now
    ]
    bookings = await uow.bookings.list_by_slots({slot.id for slot in slots})
    booked = {booking.slot_id for booking in bookings}
    deleted: list[Slot] = []
    kept: list[Slot] = []
    for slot in slots:
        if slot.id not in booked:
            slot.delete(now)
            await uow.slots.update(slot)
            deleted.append(slot)
        elif slot.status is SlotStatus.ACTIVE:
            kept.append(slot)
    return rule, deleted, summarize_slots(kept, bookings, now=now)


async def _generate_up_to_horizon(
    uow: UnitOfWork, *, rule: ScheduleRule, tz: tzinfo, now: datetime
) -> list[Slot]:
    """Слоты нового правила с сегодняшней местной даты до горизонта — последней даты, на
    которую генерация уже создавала слоты. Генерации ещё не было — слотов нет (ADR-0053)."""
    horizon = await uow.slots.last_generated_date()
    date_from = max(rule.valid_from, now.astimezone(tz).date())
    if horizon is None or date_from > horizon:
        return []
    created = domain.generate_slots(
        rules=[rule],
        exceptions=await uow.schedule_exceptions.list_overlapping(
            date_from=date_from, date_to=horizon
        ),
        existing=[],
        specialist_services=await uow.specialist_services.list(),
        room_specialists=await uow.room_specialists.list(),
        date_from=date_from,
        date_to=horizon,
        tz=tz,
    )
    for slot in created:
        slot.created_at = slot.updated_at = now
        await uow.slots.add(slot)
    return created
