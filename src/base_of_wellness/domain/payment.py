from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from base_of_wellness.domain.base import Entity
from base_of_wellness.domain.enums import PaymentKind, PaymentMethod, PaymentStage
from base_of_wellness.domain.errors import InvalidPayment


@dataclass(kw_only=True)
class Payment(Entity):
    booking_id: UUID
    kind: PaymentKind
    stage: PaymentStage
    method: PaymentMethod
    amount: int
    paid_at: datetime
    operator_id: UUID

    def __post_init__(self) -> None:
        if self.amount <= 0:
            raise InvalidPayment("Сумма платежа должна быть положительной")


def paid_total(payments: Iterable[Payment]) -> int:
    total = 0
    for payment in payments:
        if payment.is_deleted:
            continue
        if payment.kind is PaymentKind.PAYMENT:
            total += payment.amount
        else:
            total -= payment.amount
    return total


def ensure_refund_allowed(payments: Iterable[Payment], amount: int) -> None:
    if amount <= 0:
        raise InvalidPayment("Сумма возврата должна быть положительной")
    if amount > paid_total(payments):
        raise InvalidPayment("Возврат превышает оплаченное по брони")


def ensure_stage_allowed(stage: PaymentStage, *, visit_exists: bool) -> None:
    if stage is PaymentStage.AT_VISIT and not visit_exists:
        raise InvalidPayment("Оплата на посещении возможна только после отметки явки")
