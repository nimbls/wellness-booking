from datetime import datetime, timedelta
from uuid import UUID, uuid4

from base_of_wellness.domain import (
    Booking,
    BookingStatus,
    DiscountType,
    Payment,
    PaymentKind,
    PaymentMethod,
    PaymentStage,
    Slot,
    SlotStatus,
    utcnow,
)


def make_slot(
    *,
    starts_at: datetime | None = None,
    capacity: int = 5,
    status: SlotStatus = SlotStatus.ACTIVE,
) -> Slot:
    start = starts_at or utcnow() + timedelta(days=1)
    return Slot(
        room_id=uuid4(),
        specialist_id=uuid4(),
        service_id=uuid4(),
        starts_at=start,
        ends_at=start + timedelta(hours=1),
        capacity=capacity,
        status=status,
    )


def make_booking(
    *,
    price_amount: int = 150_00,
    discount_type: DiscountType | None = None,
    discount_value: int | None = None,
    status: BookingStatus = BookingStatus.ACTIVE,
    inquiry_id: UUID | None = None,
) -> Booking:
    return Booking(
        client_id=uuid4(),
        slot_id=uuid4(),
        price_amount=price_amount,
        created_by_operator_id=uuid4(),
        discount_type=discount_type,
        discount_value=discount_value,
        status=status,
        inquiry_id=inquiry_id,
    )


def make_payment(
    *,
    amount: int = 100_00,
    kind: PaymentKind = PaymentKind.PAYMENT,
    stage: PaymentStage = PaymentStage.PREPAYMENT,
    booking_id: UUID | None = None,
) -> Payment:
    return Payment(
        booking_id=booking_id or uuid4(),
        kind=kind,
        stage=stage,
        method=PaymentMethod.CASH,
        amount=amount,
        paid_at=utcnow(),
        operator_id=uuid4(),
    )
