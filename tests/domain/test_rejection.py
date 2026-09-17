from uuid import uuid4

import pytest

from base_of_wellness.domain import InvalidRejection, Rejection, RejectionKind


def test_inquiry_rejection_links_inquiry() -> None:
    rejection = Rejection.for_inquiry(
        inquiry_id=uuid4(),
        reason="Клиент не вышел на связь",
        created_by_operator_id=uuid4(),
    )
    assert rejection.kind is RejectionKind.INQUIRY_REJECTED
    assert rejection.booking_id is None


def test_no_show_links_booking() -> None:
    rejection = Rejection.for_no_show(
        booking_id=uuid4(),
        reason="Не явился",
        created_by_operator_id=uuid4(),
    )
    assert rejection.kind is RejectionKind.NO_SHOW
    assert rejection.inquiry_id is None


def test_both_links_are_rejected() -> None:
    with pytest.raises(InvalidRejection):
        Rejection(
            kind=RejectionKind.NO_SHOW,
            inquiry_id=uuid4(),
            booking_id=uuid4(),
            reason="Не явился",
            created_by_operator_id=uuid4(),
        )


def test_link_must_match_kind() -> None:
    with pytest.raises(InvalidRejection):
        Rejection(
            kind=RejectionKind.NO_SHOW,
            inquiry_id=uuid4(),
            reason="Не явился",
            created_by_operator_id=uuid4(),
        )


def test_empty_reason_is_rejected() -> None:
    with pytest.raises(InvalidRejection):
        Rejection.for_no_show(booking_id=uuid4(), reason="   ", created_by_operator_id=uuid4())
