from uuid import uuid4

import pytest

from base_of_wellness.domain import (
    Booking,
    BookingStatus,
    DiscountType,
    InvalidDiscount,
    InvalidTransition,
    utcnow,
)
from tests.domain.factories import make_booking


def test_new_booking_is_active_and_occupies_slot() -> None:
    booking = make_booking()
    assert booking.status is BookingStatus.ACTIVE
    assert booking.occupies_slot


def test_total_uses_discount() -> None:
    booking = make_booking(discount_type=DiscountType.PERCENT, discount_value=10)
    assert booking.total_amount == 135_00


def test_inconsistent_discount_pair_is_rejected() -> None:
    with pytest.raises(InvalidDiscount):
        Booking(
            client_id=uuid4(),
            slot_id=uuid4(),
            price_amount=150_00,
            created_by_operator_id=uuid4(),
            discount_value=10_00,
        )


def test_cancelled_slot_moves_booking_to_needs_attention() -> None:
    booking = make_booking()
    booking.mark_needs_attention()
    assert booking.status is BookingStatus.NEEDS_ATTENTION
    assert booking.occupies_slot


def test_completed_booking_has_no_further_transitions() -> None:
    booking = make_booking()
    booking.complete()
    assert not booking.occupies_slot
    with pytest.raises(InvalidTransition):
        booking.mark_no_show()


def test_needs_attention_can_still_be_completed() -> None:
    booking = make_booking()
    booking.mark_needs_attention()
    booking.complete()
    assert booking.status is BookingStatus.COMPLETED


def test_cancelled_by_client_is_terminal() -> None:
    booking = make_booking()
    booking.cancel_by_client()
    with pytest.raises(InvalidTransition):
        booking.complete()


def test_manual_price_change_records_operator() -> None:
    booking = make_booking()
    operator_id = uuid4()
    moment = utcnow()
    booking.change_price(price_amount=120_00, operator_id=operator_id, at=moment)
    assert booking.price_amount == 120_00
    assert booking.price_changed_by_operator_id == operator_id
    assert booking.price_changed_at == moment


def test_booking_without_inquiry_is_allowed() -> None:
    assert make_booking().inquiry_id is None
