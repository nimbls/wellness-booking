from datetime import datetime
from uuid import UUID

from base_of_wellness.application.errors import NotFound
from base_of_wellness.domain import BookingStatus, Slot, utcnow
from base_of_wellness.ports import UnitOfWork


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
