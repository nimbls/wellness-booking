import re
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from base_of_wellness.application.errors import Conflict, NotFound
from base_of_wellness.domain import (
    Booking,
    Client,
    Slot,
    normalize_phone,
    phone_digits,
    utcnow,
)
from base_of_wellness.ports import UnitOfWork

SEARCH_LIMIT = 20
LIST_LIMIT = 50

_WORDS = re.compile(r"[^\W\d_]+")


class ClientPhoneTaken(Conflict):
    """Клиент с этим телефоном уже есть: оператор выбирает его, а не заводит второго
    (ADR-0055)."""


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


async def create_client(
    uow: UnitOfWork,
    *,
    phone: str,
    full_name: str,
    email: str | None = None,
    reason_for_visit: str | None = None,
    health_notes: str | None = None,
    internal_notes: str | None = None,
    now: datetime | None = None,
) -> Client:
    """Оператор заводит клиента без заявки, например чтобы сразу записать (ADR-0018,
    ADR-0055). Телефон занят — `ClientPhoneTaken`, найденный клиент не подставляется."""
    now = now or utcnow()
    client = Client(
        full_name=full_name,
        phone=phone,
        email=email,
        reason_for_visit=reason_for_visit,
        health_notes=health_notes,
        internal_notes=internal_notes,
        created_at=now,
        updated_at=now,
    )
    async with uow:
        if await uow.clients.get_by_phone(client.phone) is not None:
            raise ClientPhoneTaken(f"Клиент с телефоном {client.phone} уже есть")
        await uow.clients.add(client)
        await uow.commit()
    return client


async def search_clients(
    uow: UnitOfWork, *, query: str | None = None, offset: int = 0
) -> list[Client]:
    """Оператор ищет клиента по части телефона и частям ФИО в одной строке (ADR-0055).

    Цифры запроса склеиваются в часть телефона: `8 916 123-45-67` найдёт `+79161234567`.
    Каждое слово из букв должно входить в `full_name` без учёта регистра и разницы «ё»
    и «е». Обезличенные не находятся. Не больше `SEARCH_LIMIT` клиентов по алфавиту
    после первых `offset`. Без запроса — все клиенты страницами по `LIST_LIMIT`
    (ADR-0059).
    """
    if query is None:
        async with uow:
            return await uow.clients.search(
                phone_part=None, name_parts=(), limit=LIST_LIMIT, offset=offset
            )
    digits = phone_digits(query)
    words = [_fold(word) for word in _WORDS.findall(query)]
    if not digits and not words:
        return []
    async with uow:
        return await uow.clients.search(
            phone_part=digits or None, name_parts=words, limit=SEARCH_LIMIT, offset=offset
        )


def _fold(text: str) -> str:
    return text.lower().replace("ё", "е")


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
