from dataclasses import dataclass
from datetime import datetime

from base_of_wellness.domain import BookingStatus, InquiryStatus, utcnow
from base_of_wellness.ports import UnitOfWork


@dataclass(frozen=True, kw_only=True)
class Alerts:
    """Что требует действия оператора (ADR-0048)."""

    new_inquiries: int
    overdue_inquiries: int
    needs_attention_bookings: int
    unmarked_bookings: int


async def get_alerts(uow: UnitOfWork, *, now: datetime | None = None) -> Alerts:
    """Счётчики для навигации: заявки `new` и `overdue`, брони `needs_attention` и не
    отмеченные брони прошедших слотов. Ничего не меняет."""
    now = now or utcnow()
    async with uow:
        inquiries = await uow.inquiries.list_by_statuses({InquiryStatus.NEW, InquiryStatus.OVERDUE})
        bookings = await uow.bookings.list_by_statuses(
            {BookingStatus.ACTIVE, BookingStatus.NEEDS_ATTENTION}
        )
        active = [booking for booking in bookings if booking.status is BookingStatus.ACTIVE]
        slots = {slot.id: slot for slot in await uow.slots.list_by_ids({b.slot_id for b in active})}
    return Alerts(
        new_inquiries=sum(1 for i in inquiries if i.status is InquiryStatus.NEW),
        overdue_inquiries=sum(1 for i in inquiries if i.status is InquiryStatus.OVERDUE),
        needs_attention_bookings=sum(
            1 for booking in bookings if booking.status is BookingStatus.NEEDS_ATTENTION
        ),
        unmarked_bookings=sum(
            1
            for booking in active
            if booking.slot_id in slots
            and booking.is_unmarked(slot_ends_at=slots[booking.slot_id].ends_at, now=now)
        ),
    )
