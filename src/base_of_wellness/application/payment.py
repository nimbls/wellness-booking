from datetime import datetime
from uuid import UUID

from base_of_wellness.application.errors import NotFound
from base_of_wellness.domain import (
    Payment,
    PaymentKind,
    PaymentMethod,
    PaymentStage,
    ensure_refund_allowed,
    ensure_stage_allowed,
    utcnow,
)
from base_of_wellness.ports import UnitOfWork


async def accept_payment(
    uow: UnitOfWork,
    *,
    operator_id: UUID,
    booking_id: UUID,
    stage: PaymentStage,
    method: PaymentMethod,
    amount: int,
    paid_at: datetime | None = None,
    now: datetime | None = None,
) -> Payment:
    """Оператор принимает платёж по брони. Этап `at_visit` — только после отметки явки.

    ADR-0011, ADR-0017.
    """
    return await _record(
        uow,
        kind=PaymentKind.PAYMENT,
        operator_id=operator_id,
        booking_id=booking_id,
        stage=stage,
        method=method,
        amount=amount,
        paid_at=paid_at,
        now=now,
    )


async def refund_payment(
    uow: UnitOfWork,
    *,
    operator_id: UUID,
    booking_id: UUID,
    stage: PaymentStage,
    method: PaymentMethod,
    amount: int,
    paid_at: datetime | None = None,
    now: datetime | None = None,
) -> Payment:
    """Оператор оформляет возврат по брони: не больше уже оплаченного.

    ADR-0011, ADR-0017.
    """
    return await _record(
        uow,
        kind=PaymentKind.REFUND,
        operator_id=operator_id,
        booking_id=booking_id,
        stage=stage,
        method=method,
        amount=amount,
        paid_at=paid_at,
        now=now,
    )


async def _record(
    uow: UnitOfWork,
    *,
    kind: PaymentKind,
    operator_id: UUID,
    booking_id: UUID,
    stage: PaymentStage,
    method: PaymentMethod,
    amount: int,
    paid_at: datetime | None,
    now: datetime | None,
) -> Payment:
    now = now or utcnow()
    async with uow:
        # Блокировка брони упорядочивает платежи по ней: возврат сверяется с оплаченным.
        booking = await uow.bookings.get_for_update(booking_id)
        if booking is None:
            raise NotFound(f"Бронь {booking_id} не найдена")
        ensure_stage_allowed(stage, visit_exists=await uow.visits.exists_for_booking(booking_id))
        if kind is PaymentKind.REFUND:
            ensure_refund_allowed(await uow.payments.list_by_booking(booking_id), amount)
        payment = Payment(
            booking_id=booking_id,
            kind=kind,
            stage=stage,
            method=method,
            amount=amount,
            paid_at=paid_at or now,
            operator_id=operator_id,
            created_at=now,
            updated_at=now,
        )
        await uow.payments.add(payment)
        await uow.commit()
    return payment
