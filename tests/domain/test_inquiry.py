from datetime import timedelta
from uuid import uuid4

import pytest

from base_of_wellness.domain import Inquiry, InquiryStatus, InvalidTransition, utcnow

PROCESSING_DAYS = 3


def make_inquiry() -> Inquiry:
    return Inquiry(client_id=uuid4())


def test_new_inquiry_is_not_overdue_before_deadline() -> None:
    inquiry = make_inquiry()
    assert not inquiry.is_overdue(
        processing_days=PROCESSING_DAYS,
        now=inquiry.created_at + timedelta(days=PROCESSING_DAYS - 1),
    )


def test_new_inquiry_is_overdue_after_deadline() -> None:
    inquiry = make_inquiry()
    assert inquiry.is_overdue(
        processing_days=PROCESSING_DAYS,
        now=inquiry.created_at + timedelta(days=PROCESSING_DAYS),
    )


def test_booked_inquiry_never_becomes_overdue() -> None:
    inquiry = make_inquiry()
    inquiry.mark_booked()
    assert not inquiry.is_overdue(
        processing_days=PROCESSING_DAYS, now=utcnow() + timedelta(days=30)
    )


def test_overdue_inquiry_can_still_be_booked() -> None:
    inquiry = make_inquiry()
    inquiry.mark_overdue()
    inquiry.mark_booked()
    assert inquiry.status is InquiryStatus.BOOKED


def test_rejected_inquiry_is_terminal() -> None:
    inquiry = make_inquiry()
    inquiry.mark_rejected()
    with pytest.raises(InvalidTransition):
        inquiry.mark_booked()


def test_overdue_cannot_repeat() -> None:
    inquiry = make_inquiry()
    inquiry.mark_overdue()
    with pytest.raises(InvalidTransition):
        inquiry.mark_overdue()
