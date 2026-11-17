from enum import StrEnum


class OperatorRole(StrEnum):
    """Права проверяет транспорт, модуль роль только хранит (ADR-0064)."""

    OPERATOR = "operator"
    OWNER = "owner"


class InquiryStatus(StrEnum):
    NEW = "new"
    OVERDUE = "overdue"
    BOOKED = "booked"
    REJECTED = "rejected"


class BookingStatus(StrEnum):
    ACTIVE = "active"
    NEEDS_ATTENTION = "needs_attention"
    CANCELLED_BY_CLIENT = "cancelled_by_client"
    COMPLETED = "completed"
    NO_SHOW = "no_show"


class SlotStatus(StrEnum):
    ACTIVE = "active"
    CANCELLED = "cancelled"


class RejectionKind(StrEnum):
    INQUIRY_REJECTED = "inquiry_rejected"
    NO_SHOW = "no_show"


class DiscountType(StrEnum):
    AMOUNT = "amount"
    PERCENT = "percent"


class PaymentKind(StrEnum):
    PAYMENT = "payment"
    REFUND = "refund"


class PaymentStage(StrEnum):
    PREPAYMENT = "prepayment"
    AT_VISIT = "at_visit"


class PaymentMethod(StrEnum):
    CASH = "cash"
    CARD = "card"
    TRANSFER = "transfer"
