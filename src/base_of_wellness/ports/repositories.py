from datetime import datetime
from typing import Protocol
from uuid import UUID

from base_of_wellness.domain import Booking, Client, Inquiry, Rejection, Service, Slot, Visit

# Чтение не возвращает удалённые записи (ADR-0016). get_for_update держит запись
# заблокированной до конца транзакции (ADR-0032).


class SlotRepository(Protocol):
    async def get_for_update(self, slot_id: UUID) -> Slot | None: ...

    async def update(self, slot: Slot) -> None: ...


class BookingRepository(Protocol):
    async def get_for_update(self, booking_id: UUID) -> Booking | None: ...

    async def add(self, booking: Booking) -> None: ...

    async def update(self, booking: Booking) -> None: ...

    async def count_occupying(self, slot_id: UUID) -> int: ...

    async def list_for_update_by_slot(self, slot_id: UUID) -> list[Booking]: ...


class ClientRepository(Protocol):
    async def get(self, client_id: UUID) -> Client | None: ...


class ServiceRepository(Protocol):
    async def get(self, service_id: UUID) -> Service | None: ...


class InquiryRepository(Protocol):
    async def get_for_update(self, inquiry_id: UUID) -> Inquiry | None: ...

    async def list_new_for_update(self, *, created_before: datetime) -> list[Inquiry]:
        """Заявки в статусе `new`, созданные не позже `created_before`."""
        ...

    async def update(self, inquiry: Inquiry) -> None: ...


class VisitRepository(Protocol):
    async def add(self, visit: Visit) -> None: ...


class RejectionRepository(Protocol):
    async def add(self, rejection: Rejection) -> None: ...
