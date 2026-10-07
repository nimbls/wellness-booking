from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from base_of_wellness.application.errors import NotFound
from base_of_wellness.domain import Booking, DiscountType, Payment, utcnow
from base_of_wellness.ports import UnitOfWork


@dataclass(frozen=True, kw_only=True)
class BookingDetails:
    """Бронь вместе с её платежами и возвратами."""

    booking: Booking
    payments: list[Payment]


async def book_slot(
    uow: UnitOfWork,
    *,
    operator_id: UUID,
    client_id: UUID,
    slot_id: UUID,
    inquiry_id: UUID | None = None,
    price_amount: int | None = None,
    discount_type: DiscountType | None = None,
    discount_value: int | None = None,
    now: datetime | None = None,
) -> Booking:
    """Оператор записывает клиента на слот, в том числе прошедший (ADR-0018, ADR-0019).

    Клиент брони может отличаться от клиента заявки (ADR-0035).
    """
    now = now or utcnow()
    async with uow:
        client = await uow.clients.get(client_id)
        if client is None:
            raise NotFound(f"Клиент {client_id} не найден")
        client.ensure_can_book()
        slot = await uow.slots.get_for_update(slot_id)
        if slot is None:
            raise NotFound(f"Слот {slot_id} не найден")
        slot.ensure_can_book(
            occupied=await uow.bookings.count_occupying(slot_id),
            by_client=False,
            now=now,
        )
        service = await uow.services.get(slot.service_id)
        if service is None:
            raise NotFound(f"Услуга {slot.service_id} не найдена")
        booking = Booking(
            client_id=client_id,
            slot_id=slot_id,
            price_amount=service.price_amount,
            created_by_operator_id=operator_id,
            discount_type=discount_type,
            discount_value=discount_value,
            inquiry_id=inquiry_id,
            created_at=now,
            updated_at=now,
        )
        if price_amount is not None and price_amount != service.price_amount:
            booking.change_price(price_amount=price_amount, operator_id=operator_id, at=now)
        if inquiry_id is not None:
            inquiry = await uow.inquiries.get_for_update(inquiry_id)
            if inquiry is None:
                raise NotFound(f"Заявка {inquiry_id} не найдена")
            inquiry.mark_booked(now)
            await uow.inquiries.update(inquiry)
        await uow.bookings.add(booking)
        await uow.commit()
    return booking


async def change_booking_price(
    uow: UnitOfWork,
    *,
    operator_id: UUID,
    booking_id: UUID,
    price_amount: int,
    now: datetime | None = None,
) -> Booking:
    """Оператор вручную меняет сумму брони в статусе `active | needs_attention`.

    Сумма, равная текущей, изменением не считается. ADR-0004, ADR-0010, ADR-0037.
    """
    now = now or utcnow()
    async with uow:
        booking = await uow.bookings.get_for_update(booking_id)
        if booking is None:
            raise NotFound(f"Бронь {booking_id} не найдена")
        booking.change_price(price_amount=price_amount, operator_id=operator_id, at=now)
        await uow.bookings.update(booking)
        await uow.commit()
    return booking


async def set_booking_discount(
    uow: UnitOfWork,
    *,
    booking_id: UUID,
    discount_type: DiscountType | None,
    discount_value: int | None,
    now: datetime | None = None,
) -> Booking:
    """Оператор задаёт, меняет или снимает скидку брони в статусе `active | needs_attention`.

    Снятие — оба поля пусты. Та же скидка изменением не считается. Автор не
    фиксируется. ADR-0012, ADR-0027, ADR-0038.
    """
    now = now or utcnow()
    async with uow:
        booking = await uow.bookings.get_for_update(booking_id)
        if booking is None:
            raise NotFound(f"Бронь {booking_id} не найдена")
        booking.set_discount(discount_type=discount_type, discount_value=discount_value, at=now)
        await uow.bookings.update(booking)
        await uow.commit()
    return booking


async def cancel_booking_by_client(
    uow: UnitOfWork,
    *,
    booking_id: UUID,
    now: datetime | None = None,
) -> Booking:
    """Клиент отменяет бронь: `active | needs_attention` → `cancelled_by_client`.

    Перенос — это отмена плюс новая бронь (ADR-0013). Платежи по брони не трогаются,
    возврат оформляется отдельно (ADR-0017).
    """
    now = now or utcnow()
    async with uow:
        booking = await uow.bookings.get_for_update(booking_id)
        if booking is None:
            raise NotFound(f"Бронь {booking_id} не найдена")
        booking.cancel_by_client(now)
        await uow.bookings.update(booking)
        await uow.commit()
    return booking


async def get_booking(uow: UnitOfWork, *, booking_id: UUID) -> BookingDetails:
    """Оператор смотрит бронь и платежи по ней. Ничего не меняет."""
    async with uow:
        booking = await uow.bookings.get(booking_id)
        if booking is None:
            raise NotFound(f"Бронь {booking_id} не найдена")
        payments = await uow.payments.list_by_booking(booking_id)
    return BookingDetails(
        booking=booking,
        payments=sorted(payments, key=lambda payment: (payment.paid_at, payment.id)),
    )
