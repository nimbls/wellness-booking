from datetime import datetime
from uuid import UUID

from base_of_wellness.application.errors import NotFound
from base_of_wellness.domain import Rejection, RejectionKind, utcnow
from base_of_wellness.ports import UnitOfWork


async def mark_no_show(
    uow: UnitOfWork,
    *,
    operator_id: UUID,
    booking_id: UUID,
    reason: str,
    now: datetime | None = None,
) -> Rejection:
    """Оператор отмечает неявку: создаётся отказ `no_show`, бронь переходит в `no_show`.

    ADR-0005, ADR-0013.
    """
    now = now or utcnow()
    async with uow:
        booking = await uow.bookings.get_for_update(booking_id)
        if booking is None:
            raise NotFound(f"Бронь {booking_id} не найдена")
        booking.mark_no_show(now)
        rejection = Rejection(
            kind=RejectionKind.NO_SHOW,
            booking_id=booking_id,
            reason=reason,
            created_by_operator_id=operator_id,
            created_at=now,
            updated_at=now,
        )
        await uow.bookings.update(booking)
        await uow.rejections.add(rejection)
        await uow.commit()
    return rejection
