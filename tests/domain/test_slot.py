from datetime import timedelta

import pytest

from base_of_wellness.domain import (
    CapacityExceeded,
    InvalidSchedule,
    InvalidTransition,
    SlotNotBookable,
    SlotStatus,
    utcnow,
)
from tests.domain.factories import make_slot


def test_free_slot_accepts_booking() -> None:
    make_slot(capacity=3).ensure_can_book(occupied=2, by_client=True)


def test_full_slot_is_rejected() -> None:
    with pytest.raises(CapacityExceeded):
        make_slot(capacity=3).ensure_can_book(occupied=3, by_client=True)


def test_cancelled_slot_is_not_bookable() -> None:
    slot = make_slot()
    slot.cancel()
    assert slot.status is SlotStatus.CANCELLED
    with pytest.raises(SlotNotBookable):
        slot.ensure_can_book(occupied=0, by_client=False)


def test_slot_cannot_be_cancelled_twice() -> None:
    slot = make_slot()
    slot.cancel()
    with pytest.raises(InvalidTransition):
        slot.cancel()


def test_client_cannot_book_past_slot() -> None:
    slot = make_slot(starts_at=utcnow() - timedelta(hours=2))
    with pytest.raises(SlotNotBookable):
        slot.ensure_can_book(occupied=0, by_client=True)


def test_operator_can_book_past_slot() -> None:
    slot = make_slot(starts_at=utcnow() - timedelta(hours=2))
    slot.ensure_can_book(occupied=0, by_client=False)


def test_zero_capacity_is_rejected() -> None:
    with pytest.raises(InvalidSchedule):
        make_slot(capacity=0)
