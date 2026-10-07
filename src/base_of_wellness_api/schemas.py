"""Тела запросов и ответов. Суммы — целые копейки (ADR-0040), время — с поясом."""

from datetime import date, datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict

from base_of_wellness.domain import (
    BookingStatus,
    DiscountType,
    InquiryStatus,
    PaymentKind,
    PaymentMethod,
    PaymentStage,
    RejectionKind,
    SlotStatus,
)


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Response(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime


class InquiryIn(Request):
    phone: str
    full_name: str
    email: str | None = None
    socials: dict[str, str] | None = None
    reason_for_visit: str | None = None
    health_notes: str | None = None
    specialist_id: UUID | None = None
    room_id: UUID | None = None
    service_id: UUID | None = None
    comment: str | None = None


class ReasonIn(Request):
    reason: str


class BookingIn(Request):
    client_id: UUID
    slot_id: UUID
    inquiry_id: UUID | None = None
    price_amount: int | None = None
    discount_type: DiscountType | None = None
    discount_value: int | None = None


class PriceIn(Request):
    price_amount: int


class DiscountIn(Request):
    """Оба поля `null` — снять скидку (ADR-0038)."""

    discount_type: DiscountType | None
    discount_value: int | None


class PaymentIn(Request):
    stage: PaymentStage
    method: PaymentMethod
    amount: int
    paid_at: AwareDatetime | None = None


class SlotIn(Request):
    room_id: UUID
    specialist_id: UUID
    service_id: UUID
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    capacity: int


class ClientOut(Response):
    full_name: str
    phone: str
    email: str | None
    socials: dict[str, str]
    reason_for_visit: str | None
    health_notes: str | None
    internal_notes: str | None
    anonymized_at: datetime | None


class InquiryOut(Response):
    client_id: UUID
    specialist_id: UUID | None
    room_id: UUID | None
    service_id: UUID | None
    comment: str | None
    status: InquiryStatus


class SlotOut(Response):
    room_id: UUID
    specialist_id: UUID
    service_id: UUID
    starts_at: datetime
    ends_at: datetime
    capacity: int
    status: SlotStatus
    schedule_rule_id: UUID | None
    local_date: date | None


class BookingOut(Response):
    client_id: UUID
    slot_id: UUID
    inquiry_id: UUID | None
    status: BookingStatus
    price_amount: int
    discount_type: DiscountType | None
    discount_value: int | None
    created_by_operator_id: UUID
    price_changed_by_operator_id: UUID | None
    price_changed_at: datetime | None


class PaymentOut(Response):
    booking_id: UUID
    kind: PaymentKind
    stage: PaymentStage
    method: PaymentMethod
    amount: int
    paid_at: datetime
    operator_id: UUID


class BookingDetailsOut(BookingOut):
    payments: list[PaymentOut]


class VisitOut(Response):
    booking_id: UUID
    marked_by_operator_id: UUID


class RejectionOut(Response):
    kind: RejectionKind
    reason: str
    inquiry_id: UUID | None
    booking_id: UUID | None
    created_by_operator_id: UUID


class ErrorOut(BaseModel):
    """`error` — имя ошибки модуля (`NotFound`, `CapacityExceeded`, …), `detail` — текст."""

    error: str
    detail: str
