from dataclasses import dataclass
from datetime import date, datetime, tzinfo
from uuid import UUID

from base_of_wellness import domain
from base_of_wellness.application.errors import NotFound
from base_of_wellness.domain import (
    Booking,
    BookingStatus,
    Client,
    Slot,
    ensure_assignment_allowed,
    is_assignment_allowed,
    utcnow,
)
from base_of_wellness.ports import UnitOfWork


@dataclass(frozen=True, kw_only=True)
class SlotGeneration:
    """Итог генерации: новые слоты и правила, пропущенные из-за снятой связи (ADR-0031)."""

    created: list[Slot]
    skipped_rule_ids: list[UUID]


async def generate_slots(
    uow: UnitOfWork,
    *,
    date_to: date,
    tz: tzinfo,
    date_from: date | None = None,
    now: datetime | None = None,
) -> SlotGeneration:
    """Система создаёт слоты из правил расписания на период по `date_to` включительно.

    Команда для внешнего планировщика, идемпотентна: слот правила на дату создаётся один
    раз (ADR-0023, ADR-0030). Пояс центра передаёт точка сборки из конфигурации
    (ADR-0029). Без `date_from` период начинается с сегодняшней местной даты (ADR-0039).
    """
    now = now or utcnow()
    date_from = date_from or now.astimezone(tz).date()
    async with uow:
        rules = await uow.schedule_rules.list_valid_between(date_from=date_from, date_to=date_to)
        specialist_services = await uow.specialist_services.list()
        room_specialists = await uow.room_specialists.list()
        created = domain.generate_slots(
            rules=rules,
            exceptions=await uow.schedule_exceptions.list_overlapping(
                date_from=date_from, date_to=date_to
            ),
            existing=await uow.slots.list_generated(date_from=date_from, date_to=date_to),
            specialist_services=specialist_services,
            room_specialists=room_specialists,
            date_from=date_from,
            date_to=date_to,
            tz=tz,
        )
        for slot in created:
            slot.created_at = slot.updated_at = now
            await uow.slots.add(slot)
        await uow.commit()
    skipped = [
        rule.id
        for rule in rules
        if not is_assignment_allowed(
            specialist_id=rule.specialist_id,
            service_id=rule.service_id,
            room_id=rule.room_id,
            specialist_services=specialist_services,
            room_specialists=room_specialists,
        )
    ]
    return SlotGeneration(created=created, skipped_rule_ids=skipped)


async def create_slot(
    uow: UnitOfWork,
    *,
    room_id: UUID,
    specialist_id: UUID,
    service_id: UUID,
    starts_at: datetime,
    ends_at: datetime,
    capacity: int,
    now: datetime | None = None,
) -> Slot:
    """Оператор заводит слот вручную, вне правил расписания (ADR-0002).

    Специалист должен оказывать услугу и работать в зале — та же проверка, что при
    генерации (ADR-0031). Исключения расписания и прошедшее время не проверяются
    (ADR-0039).
    """
    now = now or utcnow()
    async with uow:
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
        slot = Slot(
            room_id=room_id,
            specialist_id=specialist_id,
            service_id=service_id,
            starts_at=starts_at,
            ends_at=ends_at,
            capacity=capacity,
            created_at=now,
            updated_at=now,
        )
        await uow.slots.add(slot)
        await uow.commit()
    return slot


async def cancel_slot(
    uow: UnitOfWork,
    *,
    slot_id: UUID,
    now: datetime | None = None,
) -> Slot:
    """Оператор отменяет слот: слот переходит в `cancelled`, его брони в `active` — в
    `needs_attention` для разбора оператором. Брони не отменяются (ADR-0007, ADR-0013).
    """
    now = now or utcnow()
    async with uow:
        slot = await uow.slots.get_for_update(slot_id)
        if slot is None:
            raise NotFound(f"Слот {slot_id} не найден")
        slot.cancel(now)
        for booking in await uow.bookings.list_for_update_by_slot(slot_id):
            if booking.status is BookingStatus.ACTIVE:
                booking.mark_needs_attention(now)
                await uow.bookings.update(booking)
        await uow.slots.update(slot)
        await uow.commit()
    return slot


async def change_slot_capacity(
    uow: UnitOfWork,
    *,
    slot_id: UUID,
    capacity: int,
    now: datetime | None = None,
) -> Slot:
    """Оператор меняет вместимость слота, но не ниже числа броней, занимающих места
    (ADR-0053). Правило расписания слота не меняется."""
    now = now or utcnow()
    async with uow:
        slot = await uow.slots.get_for_update(slot_id)
        if slot is None:
            raise NotFound(f"Слот {slot_id} не найден")
        slot.change_capacity(capacity, occupied=await uow.bookings.count_occupying(slot_id), at=now)
        await uow.slots.update(slot)
        await uow.commit()
    return slot


@dataclass(frozen=True, kw_only=True)
class SlotSummary:
    """Слот и счётчики его броней для расписания (ADR-0048)."""

    slot: Slot
    occupied: int
    needs_attention: int
    unmarked: int


@dataclass(frozen=True, kw_only=True)
class SlotDetails:
    """Слот, его брони по времени создания и клиенты этих броней."""

    slot: Slot
    bookings: list[Booking]
    clients: dict[UUID, Client]


async def list_slots(
    uow: UnitOfWork,
    *,
    starts_from: datetime,
    starts_before: datetime,
    room_id: UUID | None = None,
    specialist_id: UUID | None = None,
    now: datetime | None = None,
) -> list[SlotSummary]:
    """Оператор смотрит расписание: слоты в любом статусе, начинающиеся в периоде
    `[starts_from, starts_before)`, по времени начала, с занятостью, бронями
    `needs_attention` и не отмеченными бронями (ADR-0048). Ничего не меняет."""
    now = now or utcnow()
    async with uow:
        slots = [
            slot
            for slot in await uow.slots.list_starting_between(
                starts_from=starts_from, starts_before=starts_before
            )
            if (room_id is None or slot.room_id == room_id)
            and (specialist_id is None or slot.specialist_id == specialist_id)
        ]
        bookings = await uow.bookings.list_by_slots({slot.id for slot in slots})
    return summarize_slots(slots, bookings, now=now)


def summarize_slots(
    slots: list[Slot], bookings: list[Booking], *, now: datetime
) -> list[SlotSummary]:
    """Сводки слотов по времени начала со счётчиками их броней (ADR-0048)."""
    by_slot: dict[UUID, list[Booking]] = {}
    for booking in bookings:
        by_slot.setdefault(booking.slot_id, []).append(booking)
    return [
        SlotSummary(
            slot=slot,
            occupied=sum(1 for b in by_slot.get(slot.id, []) if b.occupies_slot),
            needs_attention=sum(
                1 for b in by_slot.get(slot.id, []) if b.status is BookingStatus.NEEDS_ATTENTION
            ),
            unmarked=sum(
                1
                for b in by_slot.get(slot.id, [])
                if b.is_unmarked(slot_ends_at=slot.ends_at, now=now)
            ),
        )
        for slot in sorted(slots, key=lambda slot: (slot.starts_at, slot.id))
    ]


async def get_slot(uow: UnitOfWork, *, slot_id: UUID) -> SlotDetails:
    """Оператор смотрит слот и записанных на него клиентов. Ничего не меняет."""
    async with uow:
        slot = await uow.slots.get(slot_id)
        if slot is None:
            raise NotFound(f"Слот {slot_id} не найден")
        bookings = await uow.bookings.list_by_slots({slot_id})
        clients = await uow.clients.list_by_ids({booking.client_id for booking in bookings})
    return SlotDetails(
        slot=slot,
        bookings=sorted(bookings, key=lambda booking: (booking.created_at, booking.id)),
        clients={client.id: client for client in clients},
    )
