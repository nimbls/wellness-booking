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


async def reject_inquiry(
    uow: UnitOfWork,
    *,
    operator_id: UUID,
    inquiry_id: UUID,
    reason: str,
    now: datetime | None = None,
) -> Rejection:
    """Оператор отказывает по заявке: создаётся отказ `inquiry_rejected`, заявка
    переходит в `rejected`.

    ADR-0005, ADR-0008.
    """
    now = now or utcnow()
    async with uow:
        inquiry = await uow.inquiries.get_for_update(inquiry_id)
        if inquiry is None:
            raise NotFound(f"Заявка {inquiry_id} не найдена")
        inquiry.mark_rejected(now)
        rejection = Rejection(
            kind=RejectionKind.INQUIRY_REJECTED,
            inquiry_id=inquiry_id,
            reason=reason,
            created_by_operator_id=operator_id,
            created_at=now,
            updated_at=now,
        )
        await uow.inquiries.update(inquiry)
        await uow.rejections.add(rejection)
        await uow.commit()
    return rejection
