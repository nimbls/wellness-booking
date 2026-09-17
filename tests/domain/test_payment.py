import pytest

from base_of_wellness.domain import (
    InvalidPayment,
    PaymentKind,
    PaymentStage,
    ensure_refund_allowed,
    ensure_stage_allowed,
    paid_total,
)
from tests.domain.factories import make_payment


def test_paid_total_sums_payments_and_subtracts_refunds() -> None:
    payments = [
        make_payment(amount=100_00),
        make_payment(amount=50_00, stage=PaymentStage.AT_VISIT),
        make_payment(amount=30_00, kind=PaymentKind.REFUND),
    ]
    assert paid_total(payments) == 120_00


def test_deleted_payment_is_ignored() -> None:
    payment = make_payment(amount=100_00)
    payment.delete()
    assert paid_total([payment]) == 0


def test_zero_payment_is_rejected() -> None:
    with pytest.raises(InvalidPayment):
        make_payment(amount=0)


def test_refund_cannot_exceed_paid() -> None:
    payments = [make_payment(amount=100_00)]
    ensure_refund_allowed(payments, 100_00)
    with pytest.raises(InvalidPayment):
        ensure_refund_allowed(payments, 100_01)


def test_payment_at_visit_requires_visit() -> None:
    ensure_stage_allowed(PaymentStage.PREPAYMENT, visit_exists=False)
    with pytest.raises(InvalidPayment):
        ensure_stage_allowed(PaymentStage.AT_VISIT, visit_exists=False)
