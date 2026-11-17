from base_of_wellness.domain.base import Entity, new_id, utcnow
from base_of_wellness.domain.booking import OCCUPYING_STATUSES, Booking
from base_of_wellness.domain.catalog import Room, Service
from base_of_wellness.domain.client import Client
from base_of_wellness.domain.enums import (
    BookingStatus,
    DiscountType,
    InquiryStatus,
    OperatorRole,
    PaymentKind,
    PaymentMethod,
    PaymentStage,
    RejectionKind,
    SlotStatus,
)
from base_of_wellness.domain.errors import (
    AlreadyDeleted,
    AssignmentNotAllowed,
    CapacityExceeded,
    ClientAnonymized,
    DomainError,
    InvalidDiscount,
    InvalidPayment,
    InvalidPhone,
    InvalidPrice,
    InvalidRejection,
    InvalidSchedule,
    InvalidTransition,
    PriceChangeNotAllowed,
    SlotNotBookable,
    StillInUse,
)
from base_of_wellness.domain.inquiry import Inquiry
from base_of_wellness.domain.money import apply_discount, validate_discount, validate_price
from base_of_wellness.domain.payment import (
    Payment,
    ensure_refund_allowed,
    ensure_stage_allowed,
    paid_total,
)
from base_of_wellness.domain.phone import normalize_phone, phone_digits
from base_of_wellness.domain.rejection import Rejection
from base_of_wellness.domain.schedule import (
    ScheduleException,
    ScheduleRule,
    Slot,
    generate_slots,
)
from base_of_wellness.domain.staff import (
    Operator,
    RoomSpecialist,
    Specialist,
    SpecialistService,
    ensure_assignment_allowed,
    is_assignment_allowed,
)
from base_of_wellness.domain.visit import Visit

__all__ = [
    "OCCUPYING_STATUSES",
    "AlreadyDeleted",
    "AssignmentNotAllowed",
    "Booking",
    "BookingStatus",
    "CapacityExceeded",
    "Client",
    "ClientAnonymized",
    "DiscountType",
    "DomainError",
    "Entity",
    "Inquiry",
    "InquiryStatus",
    "InvalidDiscount",
    "InvalidPayment",
    "InvalidPhone",
    "InvalidPrice",
    "InvalidRejection",
    "InvalidSchedule",
    "InvalidTransition",
    "Operator",
    "OperatorRole",
    "Payment",
    "PaymentKind",
    "PaymentMethod",
    "PaymentStage",
    "PriceChangeNotAllowed",
    "Rejection",
    "RejectionKind",
    "Room",
    "RoomSpecialist",
    "ScheduleException",
    "ScheduleRule",
    "Service",
    "Slot",
    "SlotNotBookable",
    "SlotStatus",
    "Specialist",
    "SpecialistService",
    "StillInUse",
    "Visit",
    "apply_discount",
    "ensure_assignment_allowed",
    "ensure_refund_allowed",
    "ensure_stage_allowed",
    "generate_slots",
    "is_assignment_allowed",
    "new_id",
    "normalize_phone",
    "paid_total",
    "phone_digits",
    "utcnow",
    "validate_discount",
    "validate_price",
]
