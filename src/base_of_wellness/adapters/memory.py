from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime
from types import TracebackType
from typing import Self
from uuid import UUID

from base_of_wellness.domain import (
    OCCUPYING_STATUSES,
    Booking,
    Client,
    Entity,
    Inquiry,
    InquiryStatus,
    Payment,
    Rejection,
    Room,
    Service,
    Slot,
    Specialist,
    Visit,
)


@dataclass
class MemoryStore:
    """Данные хранилища в памяти. Заменяет БД до этапа 3 (`docs/roadmap.md`)."""

    slots: dict[UUID, Slot] = field(default_factory=dict)
    bookings: dict[UUID, Booking] = field(default_factory=dict)
    clients: dict[UUID, Client] = field(default_factory=dict)
    services: dict[UUID, Service] = field(default_factory=dict)
    specialists: dict[UUID, Specialist] = field(default_factory=dict)
    rooms: dict[UUID, Room] = field(default_factory=dict)
    inquiries: dict[UUID, Inquiry] = field(default_factory=dict)
    visits: dict[UUID, Visit] = field(default_factory=dict)
    rejections: dict[UUID, Rejection] = field(default_factory=dict)
    payments: dict[UUID, Payment] = field(default_factory=dict)


def _alive[T: Entity](items: dict[UUID, T], item_id: UUID) -> T | None:
    item = items.get(item_id)
    if item is None or item.is_deleted:
        return None
    return item


class MemorySlotRepository:
    def __init__(self, items: dict[UUID, Slot]) -> None:
        self._items = items

    async def get_for_update(self, slot_id: UUID) -> Slot | None:
        return _alive(self._items, slot_id)

    async def update(self, slot: Slot) -> None:
        self._items[slot.id] = slot


class MemoryBookingRepository:
    def __init__(self, items: dict[UUID, Booking]) -> None:
        self._items = items

    async def get_for_update(self, booking_id: UUID) -> Booking | None:
        return _alive(self._items, booking_id)

    async def add(self, booking: Booking) -> None:
        self._items[booking.id] = booking

    async def update(self, booking: Booking) -> None:
        self._items[booking.id] = booking

    async def count_occupying(self, slot_id: UUID) -> int:
        return sum(
            1
            for booking in self._items.values()
            if booking.slot_id == slot_id
            and not booking.is_deleted
            and booking.status in OCCUPYING_STATUSES
        )

    async def list_for_update_by_slot(self, slot_id: UUID) -> list[Booking]:
        return [
            booking
            for booking in self._items.values()
            if booking.slot_id == slot_id and not booking.is_deleted
        ]


class MemoryClientRepository:
    def __init__(self, items: dict[UUID, Client]) -> None:
        self._items = items

    async def get(self, client_id: UUID) -> Client | None:
        return _alive(self._items, client_id)

    async def get_for_update(self, client_id: UUID) -> Client | None:
        return _alive(self._items, client_id)

    async def get_by_phone(self, phone: str) -> Client | None:
        for client in self._items.values():
            if client.phone == phone and not client.is_deleted and not client.is_anonymized:
                return client
        return None

    async def add(self, client: Client) -> None:
        self._items[client.id] = client

    async def update(self, client: Client) -> None:
        self._items[client.id] = client


class MemoryServiceRepository:
    def __init__(self, items: dict[UUID, Service]) -> None:
        self._items = items

    async def get(self, service_id: UUID) -> Service | None:
        return _alive(self._items, service_id)


class MemorySpecialistRepository:
    def __init__(self, items: dict[UUID, Specialist]) -> None:
        self._items = items

    async def get(self, specialist_id: UUID) -> Specialist | None:
        return _alive(self._items, specialist_id)


class MemoryRoomRepository:
    def __init__(self, items: dict[UUID, Room]) -> None:
        self._items = items

    async def get(self, room_id: UUID) -> Room | None:
        return _alive(self._items, room_id)


class MemoryInquiryRepository:
    def __init__(self, items: dict[UUID, Inquiry]) -> None:
        self._items = items

    async def get_for_update(self, inquiry_id: UUID) -> Inquiry | None:
        return _alive(self._items, inquiry_id)

    async def add(self, inquiry: Inquiry) -> None:
        self._items[inquiry.id] = inquiry

    async def list_new_for_update(self, *, created_before: datetime) -> list[Inquiry]:
        return [
            inquiry
            for inquiry in self._items.values()
            if inquiry.status is InquiryStatus.NEW
            and inquiry.created_at <= created_before
            and not inquiry.is_deleted
        ]

    async def update(self, inquiry: Inquiry) -> None:
        self._items[inquiry.id] = inquiry


class MemoryVisitRepository:
    def __init__(self, items: dict[UUID, Visit]) -> None:
        self._items = items

    async def add(self, visit: Visit) -> None:
        self._items[visit.id] = visit

    async def exists_for_booking(self, booking_id: UUID) -> bool:
        return any(
            visit.booking_id == booking_id and not visit.is_deleted
            for visit in self._items.values()
        )


class MemoryRejectionRepository:
    def __init__(self, items: dict[UUID, Rejection]) -> None:
        self._items = items

    async def add(self, rejection: Rejection) -> None:
        self._items[rejection.id] = rejection


class MemoryPaymentRepository:
    def __init__(self, items: dict[UUID, Payment]) -> None:
        self._items = items

    async def add(self, payment: Payment) -> None:
        self._items[payment.id] = payment

    async def list_by_booking(self, booking_id: UUID) -> list[Payment]:
        return [
            payment
            for payment in self._items.values()
            if payment.booking_id == booking_id and not payment.is_deleted
        ]


class MemoryUnitOfWork:
    """Сценарий работает с копией данных; commit() переносит копию в хранилище.

    Блокировок нет: рассчитано на сценарии, идущие по одному.
    """

    slots: MemorySlotRepository
    bookings: MemoryBookingRepository
    clients: MemoryClientRepository
    services: MemoryServiceRepository
    specialists: MemorySpecialistRepository
    rooms: MemoryRoomRepository
    inquiries: MemoryInquiryRepository
    visits: MemoryVisitRepository
    rejections: MemoryRejectionRepository
    payments: MemoryPaymentRepository

    def __init__(self, store: MemoryStore) -> None:
        self._store = store
        self._begin()

    async def __aenter__(self) -> Self:
        self._begin()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.rollback()

    async def commit(self) -> None:
        self._store.__dict__.update(deepcopy(self._work).__dict__)
        self._begin()

    async def rollback(self) -> None:
        self._begin()

    def _begin(self) -> None:
        self._work = deepcopy(self._store)
        self.slots = MemorySlotRepository(self._work.slots)
        self.bookings = MemoryBookingRepository(self._work.bookings)
        self.clients = MemoryClientRepository(self._work.clients)
        self.services = MemoryServiceRepository(self._work.services)
        self.specialists = MemorySpecialistRepository(self._work.specialists)
        self.rooms = MemoryRoomRepository(self._work.rooms)
        self.inquiries = MemoryInquiryRepository(self._work.inquiries)
        self.visits = MemoryVisitRepository(self._work.visits)
        self.rejections = MemoryRejectionRepository(self._work.rejections)
        self.payments = MemoryPaymentRepository(self._work.payments)
