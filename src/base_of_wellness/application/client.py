from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from base_of_wellness.application.errors import NotFound
from base_of_wellness.domain import Booking, Client, Slot, normalize_phone, utcnow
from base_of_wellness.ports import UnitOfWork


@dataclass(frozen=True, kw_only=True)
class ClientBooking:
    """Бронь клиента и её слот."""

    booking: Booking
    slot: Slot


async def anonymize_client(
    uow: UnitOfWork,
    *,
    client_id: UUID,
    now: datetime | None = None,
) -> Client:
    """Персональные данные клиента затираются заглушками, проставляется `anonymized_at`.

    Брони, посещения, отказы и платежи остаются. Необратимо: повторное обезличивание
    отклоняется ошибкой `ClientAnonymized` (ADR-0016, ADR-0026, ADR-0028).
    """
    now = now or utcnow()
    async with uow:
        client = await uow.clients.get_for_update(client_id)
        if client is None:
            raise NotFound(f"Клиент {client_id} не найден")
        client.anonymize(now)
        await uow.clients.update(client)
        await uow.commit()
    return client


async def find_client_by_phone(uow: UnitOfWork, *, phone: str) -> Client:
    """Оператор ищет клиента по телефону в любом написании. Обезличенные не находятся
    (ADR-0015, ADR-0016)."""
    phone = normalize_phone(phone)
    async with uow:
        client = await uow.clients.get_by_phone(phone)
    if client is None:
        raise NotFound(f"Клиент с телефоном {phone} не найден")
    return client


async def get_client(uow: UnitOfWork, *, client_id: UUID) -> Client:
    """Оператор открывает карточку клиента, в том числе обезличенного. Ничего не меняет."""
    async with uow:
        client = await uow.clients.get(client_id)
    if client is None:
        raise NotFound(f"Клиент {client_id} не найден")
    return client


async def list_client_bookings(uow: UnitOfWork, *, client_id: UUID) -> list[ClientBooking]:
    """Оператор смотрит историю броней клиента, сначала самые поздние слоты (ADR-0048).
    Брони удалённых слотов не показываются. Ничего не меняет."""
    async with uow:
        if await uow.clients.get(client_id) is None:
            raise NotFound(f"Клиент {client_id} не найден")
        bookings = await uow.bookings.list_by_client(client_id)
        slots = {
            slot.id: slot
            for slot in await uow.slots.list_by_ids({booking.slot_id for booking in bookings})
        }
    entries = [
        ClientBooking(booking=booking, slot=slots[booking.slot_id])
        for booking in bookings
        if booking.slot_id in slots
    ]
    return sorted(entries, key=lambda e: (e.slot.starts_at, e.booking.id), reverse=True)
