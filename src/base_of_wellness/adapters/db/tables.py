"""Таблицы PostgreSQL по `docs/schema.md` (ADR-0040, ADR-0041).

Модели только описывают схему: репозитории пишут и читают через них строки и
собирают доменные объекты сами (ADR-0021).
"""

from datetime import date, datetime, time
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Dialect,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    SmallInteger,
    Text,
    Time,
    TypeDecorator,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from base_of_wellness.adapters.call_links import CallKind
from base_of_wellness.domain import (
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

NAMING_CONVENTION = {
    "pk": "pk_%(table_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
}

PHONE_PATTERN = r"^\+[0-9]{11,15}$"
ALIVE = "deleted_at IS NULL"


class StrEnumText[E: StrEnum](TypeDecorator[E]):
    """Перечисление как `text`; допустимые значения держит `CHECK` (ADR-0040)."""

    impl = Text
    cache_ok = True

    def __init__(self, enum_cls: type[E]) -> None:
        super().__init__()
        self.enum_cls = enum_cls

    def process_bind_param(self, value: E | None, dialect: Dialect) -> str | None:
        return None if value is None else self.enum_cls(value).value

    def process_result_value(self, value: Any | None, dialect: Dialect) -> E | None:
        return None if value is None else self.enum_cls(value)


def _in(column: str, enum_cls: type[StrEnum]) -> CheckConstraint:
    values = ", ".join(f"'{member.value}'" for member in enum_cls)
    return CheckConstraint(f"{column} IN ({values})", name=column)


def _phone(column: str = "phone") -> CheckConstraint:
    return CheckConstraint(f"{column} ~ '{PHONE_PATTERN}'", name=f"{column}_format")


def _fk(target: str, *, nullable: bool = False) -> Mapped[Any]:
    return mapped_column(ForeignKey(f"{target}.id", ondelete="RESTRICT"), nullable=nullable)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class EntityRow(Base):
    """Общие колонки: ключ из приложения (ADR-0003), время и мягкое удаление (ADR-0016)."""

    __abstract__ = True

    id: Mapped[UUID] = mapped_column(primary_key=True, sort_order=-1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ClientRow(EntityRow):
    __tablename__ = "clients"

    full_name: Mapped[str] = mapped_column(Text)
    phone: Mapped[str] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(Text)
    socials: Mapped[dict[str, str]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    reason_for_visit: Mapped[str | None] = mapped_column(Text)
    health_notes: Mapped[str | None] = mapped_column(Text)
    internal_notes: Mapped[str | None] = mapped_column(Text)
    anonymized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        _phone(),
        Index(
            "uq_clients_phone_alive",
            "phone",
            unique=True,
            postgresql_where=text(f"{ALIVE} AND anonymized_at IS NULL"),
        ),
    )


class SpecialistRow(EntityRow):
    __tablename__ = "specialists"

    full_name: Mapped[str] = mapped_column(Text)
    phone: Mapped[str] = mapped_column(Text)
    public_bio: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (_phone(),)


class OperatorRow(EntityRow):
    __tablename__ = "operators"

    full_name: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    role: Mapped[OperatorRole] = mapped_column(
        StrEnumText(OperatorRole), server_default=OperatorRole.OPERATOR.value
    )

    __table_args__ = (_phone(), _in("role", OperatorRole))


class RoomRow(EntityRow):
    __tablename__ = "rooms"

    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)


class ServiceRow(EntityRow):
    __tablename__ = "services"

    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    price_amount: Mapped[int] = mapped_column(BigInteger)

    __table_args__ = (CheckConstraint("price_amount >= 0", name="price_amount"),)


class SpecialistServiceRow(EntityRow):
    __tablename__ = "specialist_services"

    specialist_id: Mapped[UUID] = _fk("specialists")
    service_id: Mapped[UUID] = _fk("services")

    __table_args__ = (
        Index(
            "uq_specialist_services_pair_alive",
            "specialist_id",
            "service_id",
            unique=True,
            postgresql_where=text(ALIVE),
        ),
    )


class RoomSpecialistRow(EntityRow):
    __tablename__ = "room_specialists"

    room_id: Mapped[UUID] = _fk("rooms")
    specialist_id: Mapped[UUID] = _fk("specialists")

    __table_args__ = (
        Index(
            "uq_room_specialists_pair_alive",
            "room_id",
            "specialist_id",
            unique=True,
            postgresql_where=text(ALIVE),
        ),
    )


class ScheduleRuleRow(EntityRow):
    __tablename__ = "schedule_rules"

    room_id: Mapped[UUID] = _fk("rooms")
    specialist_id: Mapped[UUID] = _fk("specialists")
    service_id: Mapped[UUID] = _fk("services")
    weekday: Mapped[int] = mapped_column(SmallInteger)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    capacity: Mapped[int] = mapped_column(Integer)
    valid_from: Mapped[date] = mapped_column(Date)
    valid_until: Mapped[date | None] = mapped_column(Date)

    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday"),
        CheckConstraint("start_time < end_time", name="time_order"),
        CheckConstraint("capacity >= 1", name="capacity"),
        CheckConstraint("valid_until IS NULL OR valid_until >= valid_from", name="valid_order"),
    )


class ScheduleExceptionRow(EntityRow):
    __tablename__ = "schedule_exceptions"

    specialist_id: Mapped[UUID | None] = _fk("specialists", nullable=True)
    room_id: Mapped[UUID | None] = _fk("rooms", nullable=True)
    date_from: Mapped[date] = mapped_column(Date)
    date_to: Mapped[date] = mapped_column(Date)
    reason: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint("specialist_id IS NOT NULL OR room_id IS NOT NULL", name="target"),
        CheckConstraint("date_to >= date_from", name="date_order"),
        Index(None, "date_from", "date_to"),
    )


class SlotRow(EntityRow):
    __tablename__ = "slots"

    schedule_rule_id: Mapped[UUID | None] = _fk("schedule_rules", nullable=True)
    local_date: Mapped[date | None] = mapped_column(Date, index=True)
    room_id: Mapped[UUID] = _fk("rooms")
    specialist_id: Mapped[UUID] = _fk("specialists")
    service_id: Mapped[UUID] = _fk("services")
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    capacity: Mapped[int] = mapped_column(Integer)
    status: Mapped[SlotStatus] = mapped_column(StrEnumText(SlotStatus))

    __table_args__ = (
        _in("status", SlotStatus),
        CheckConstraint("starts_at < ends_at", name="time_order"),
        CheckConstraint("capacity >= 1", name="capacity"),
        CheckConstraint("(schedule_rule_id IS NULL) = (local_date IS NULL)", name="rule_date"),
        # Без условия по deleted_at: отменённый и удалённый слот занимают дату (ADR-0041).
        UniqueConstraint("schedule_rule_id", "local_date"),
    )


class InquiryRow(EntityRow):
    __tablename__ = "inquiries"

    client_id: Mapped[UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="RESTRICT"), index=True
    )
    specialist_id: Mapped[UUID | None] = _fk("specialists", nullable=True)
    room_id: Mapped[UUID | None] = _fk("rooms", nullable=True)
    service_id: Mapped[UUID | None] = _fk("services", nullable=True)
    comment: Mapped[str | None] = mapped_column(Text)
    status: Mapped[InquiryStatus] = mapped_column(StrEnumText(InquiryStatus))
    created_by_operator_id: Mapped[UUID | None] = _fk("operators", nullable=True)

    __table_args__ = (
        _in("status", InquiryStatus),
        Index(
            "ix_inquiries_created_at_new",
            "created_at",
            postgresql_where=text("status = 'new'"),
        ),
    )


class BookingRow(EntityRow):
    __tablename__ = "bookings"

    client_id: Mapped[UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="RESTRICT"), index=True
    )
    slot_id: Mapped[UUID] = mapped_column(ForeignKey("slots.id", ondelete="RESTRICT"), index=True)
    inquiry_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("inquiries.id", ondelete="RESTRICT"), index=True
    )
    created_by_operator_id: Mapped[UUID] = _fk("operators")
    price_changed_by_operator_id: Mapped[UUID | None] = _fk("operators", nullable=True)
    price_amount: Mapped[int] = mapped_column(BigInteger)
    discount_type: Mapped[DiscountType | None] = mapped_column(StrEnumText(DiscountType))
    discount_value: Mapped[int | None] = mapped_column(BigInteger)
    status: Mapped[BookingStatus] = mapped_column(StrEnumText(BookingStatus))
    price_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        _in("status", BookingStatus),
        CheckConstraint("price_amount >= 0", name="price_amount"),
        CheckConstraint("(discount_type IS NULL) = (discount_value IS NULL)", name="discount_pair"),
        _in("discount_type", DiscountType),
        CheckConstraint("discount_value > 0", name="discount_value"),
        CheckConstraint(
            "discount_type <> 'percent' OR discount_value <= 100", name="discount_percent"
        ),
        CheckConstraint(
            "(price_changed_by_operator_id IS NULL) = (price_changed_at IS NULL)",
            name="price_change_pair",
        ),
    )


class PaymentRow(EntityRow):
    __tablename__ = "payments"

    booking_id: Mapped[UUID] = mapped_column(
        ForeignKey("bookings.id", ondelete="RESTRICT"), index=True
    )
    operator_id: Mapped[UUID] = _fk("operators")
    kind: Mapped[PaymentKind] = mapped_column(StrEnumText(PaymentKind))
    stage: Mapped[PaymentStage] = mapped_column(StrEnumText(PaymentStage))
    method: Mapped[PaymentMethod] = mapped_column(StrEnumText(PaymentMethod))
    amount: Mapped[int] = mapped_column(BigInteger)
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        _in("kind", PaymentKind),
        _in("stage", PaymentStage),
        _in("method", PaymentMethod),
        CheckConstraint("amount > 0", name="amount"),
    )


class VisitRow(EntityRow):
    __tablename__ = "visits"

    booking_id: Mapped[UUID] = _fk("bookings")
    marked_by_operator_id: Mapped[UUID] = _fk("operators")

    __table_args__ = (
        Index(
            "uq_visits_booking_id_alive",
            "booking_id",
            unique=True,
            postgresql_where=text(ALIVE),
        ),
    )


class RejectionRow(EntityRow):
    __tablename__ = "rejections"

    kind: Mapped[RejectionKind] = mapped_column(StrEnumText(RejectionKind))
    inquiry_id: Mapped[UUID | None] = _fk("inquiries", nullable=True)
    booking_id: Mapped[UUID | None] = _fk("bookings", nullable=True)
    reason: Mapped[str] = mapped_column(Text)
    created_by_operator_id: Mapped[UUID] = _fk("operators")

    __table_args__ = (
        _in("kind", RejectionKind),
        CheckConstraint(
            "(kind = 'inquiry_rejected' AND inquiry_id IS NOT NULL AND booking_id IS NULL) "
            "OR (kind = 'no_show' AND booking_id IS NOT NULL AND inquiry_id IS NULL)",
            name="target",
        ),
        Index(
            "uq_rejections_inquiry_id_alive",
            "inquiry_id",
            unique=True,
            postgresql_where=text(ALIVE),
        ),
        Index(
            "uq_rejections_booking_id_alive",
            "booking_id",
            unique=True,
            postgresql_where=text(ALIVE),
        ),
    )


class AccessLogEntryRow(Base):
    """Запись журнала доступа (ADR-0051). Только добавление: без `updated_at` и мягкого
    удаления, записи старше срока хранения удаляются физически."""

    __tablename__ = "access_log_entries"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    operator_id: Mapped[UUID] = _fk("operators")
    method: Mapped[str] = mapped_column(Text)
    path: Mapped[str] = mapped_column(Text)
    query: Mapped[str | None] = mapped_column(Text)
    status_code: Mapped[int] = mapped_column(SmallInteger)
    ip: Mapped[str | None] = mapped_column(Text)
    user_agent: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        Index("ix_access_log_entries_at", "at"),
        Index("ix_access_log_entries_operator_id_at", "operator_id", "at"),
    )


class OperatorTokenRow(Base):
    """Токен оператора (ADR-0063): хранится только SHA-256. Отзыв — `revoked_at`, строки
    не удаляются."""

    __tablename__ = "operator_tokens"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    operator_id: Mapped[UUID] = _fk("operators")
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (Index("ix_operator_tokens_operator_id", "operator_id"),)


class OperatorInvitationRow(Base):
    """Приглашение оператора (ADR-0063): хранится только SHA-256 кода. Принятое —
    `accepted_at` и оператор, которого оно завело."""

    __tablename__ = "operator_invitations"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    code_hash: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    operator_id: Mapped[UUID | None] = _fk("operators", nullable=True)

    __table_args__ = (
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        CheckConstraint(
            "(accepted_at IS NULL) = (operator_id IS NULL)", name="accepted_with_operator"
        ),
    )


class CallLinkRow(Base):
    """Ссылка на видеозвонок (ADR-0065): хранится только SHA-256 кода. Служебная запись
    транспорта, как токены операторов: без `updated_at` и мягкого удаления."""

    __tablename__ = "call_links"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    created_by_operator_id: Mapped[UUID] = _fk("operators")
    kind: Mapped[CallKind] = mapped_column(
        StrEnumText(CallKind), server_default=CallKind.INDIVIDUAL.value
    )
    room: Mapped[str] = mapped_column(Text, unique=True)
    code_hash: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        _in("kind", CallKind),
        Index("ix_call_links_created_by_operator_id", "created_by_operator_id"),
        Index(
            "ix_call_links_started_at_open", "started_at", postgresql_where=text("ended_at IS NULL")
        ),
    )
