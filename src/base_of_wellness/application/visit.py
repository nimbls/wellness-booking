from datetime import datetime
from uuid import UUID

from base_of_wellness.application.errors import NotFound
from base_of_wellness.domain import Visit, utcnow
from base_of_wellness.ports import UnitOfWork


async def mark_visit(
    uow: UnitOfWork,
    *,
    operator_id: UUID,
    booking_id: UUID,
    now: datetime | None = None,
) -> Visit:
    """Оператор отмечает явку: создаётся посещение, бронь переходит в `completed` (ADR-0013)."""
    now = now or utcnow()
    async with uow:
        booking = await uow.bookings.get_for_update(booking_id)
        if booking is None:
            raise NotFound(f"Бронь {booking_id} не найдена")
        booking.complete(now)
        visit = Visit(
            booking_id=booking_id,
            marked_by_operator_id=operator_id,
            created_at=now,
            updated_at=now,
        )
        await uow.bookings.update(booking)
        await uow.visits.add(visit)
        await uow.commit()
    return visit
