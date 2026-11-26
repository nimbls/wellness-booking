"""Тела запросов и ответов. Суммы — целые копейки (ADR-0040), время — с поясом.

Поля запросов ограничены по длине и величине (ADR-0051): мусор не попадает в БД, а
слишком большие числа не доходят до переполнения столбцов.
"""

from datetime import date, datetime, time
from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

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
from base_of_wellness_api.calls import CallStatus

MAX_AMOUNT = 10_000_000_000  # 100 млн ₽ в копейках
MAX_CAPACITY = 1000
MAX_SOCIALS = 10
MAX_CALL_NAME = 40  # имя клиента в групповом звонке, подпись под видео (ADR-0067)

Phone = Annotated[str, Field(max_length=32)]
Name = Annotated[str, Field(max_length=200)]
Email = Annotated[str, Field(max_length=254)]
Note = Annotated[str, Field(max_length=4000)]
SocialKey = Annotated[str, Field(max_length=50)]
SocialValue = Annotated[str, Field(max_length=200)]
Amount = Annotated[int, Field(le=MAX_AMOUNT)]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Response(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime


class InquiryIn(Request):
    phone: Phone
    full_name: Name
    email: Email | None = None
    socials: Annotated[dict[SocialKey, SocialValue], Field(max_length=MAX_SOCIALS)] | None = None
    reason_for_visit: Note | None = None
    health_notes: Note | None = None
    specialist_id: UUID | None = None
    room_id: UUID | None = None
    service_id: UUID | None = None
    comment: Note | None = None


class ClientIn(Request):
    """Новый клиент без заявки; телефон занят — 409 (ADR-0055)."""

    phone: Phone
    full_name: Annotated[str, Field(min_length=1, max_length=200)]
    email: Email | None = None
    reason_for_visit: Note | None = None
    health_notes: Note | None = None
    internal_notes: Note | None = None


class InvitationAcceptanceIn(Request):
    """Данные сотрудника по ссылке-приглашению (ADR-0063). Код — из адреса после `#`."""

    code: Annotated[str, Field(min_length=1, max_length=100)]
    full_name: Annotated[str, Field(min_length=1, max_length=200, pattern=r"\S")]
    phone: Phone | None = None


class InvitationAcceptanceOut(BaseModel):
    """Токен показывается один раз: в БД хранится только его хэш."""

    operator_id: UUID
    full_name: str
    token: str


class MeOut(BaseModel):
    """Кто вошёл: интерфейс показывает функции владельца только ему (ADR-0064)."""

    operator_id: UUID
    full_name: str
    role: OperatorRole


class CallLinkOut(BaseModel):
    """Ссылка на видеозвонок (ADR-0065). Сама ссылка видна только при создании: в БД —
    хэш кода. `ends_at` — до какого момента по ней можно войти."""

    id: UUID
    kind: CallKind
    status: CallStatus
    created_at: datetime
    expires_at: datetime
    started_at: datetime | None
    ended_at: datetime | None
    ends_at: datetime


class CallLinkCreatedOut(BaseModel):
    """Код для адреса `/app/call.html#<код>` — один раз."""

    link: CallLinkOut
    code: str


class CallLinkIn(Request):
    """Вид звонка: индивидуальный (ADR-0065) или групповой (ADR-0067)."""

    kind: CallKind = CallKind.INDIVIDUAL


class CallEntryIn(Request):
    """Код из адреса ссылки после `#` (ADR-0065). В групповой звонок — ещё имя, которое
    увидит тренер, и ключ устройства из браузера клиента (ADR-0067)."""

    code: Annotated[str, Field(min_length=1, max_length=100)]
    device: Annotated[str, Field(min_length=16, max_length=100)] | None = None
    name: Annotated[str, Field(max_length=MAX_CALL_NAME)] | None = None


class CallEntryOut(BaseModel):
    """Вход в комнату LiveKit: адрес сервера и JWT на 10 минут (ADR-0065)."""

    url: str
    token: str
    kind: CallKind
    ends_at: datetime


class ReasonIn(Request):
    reason: Note


class BookingIn(Request):
    client_id: UUID
    slot_id: UUID
    inquiry_id: UUID | None = None
    price_amount: Amount | None = None
    discount_type: DiscountType | None = None
    discount_value: Amount | None = None


class PriceIn(Request):
    price_amount: Amount


class DiscountIn(Request):
    """Оба поля `null` — снять скидку (ADR-0038)."""

    discount_type: DiscountType | None
    discount_value: Amount | None


class PaymentIn(Request):
    stage: PaymentStage
    method: PaymentMethod
    amount: Amount
    paid_at: AwareDatetime | None = None


class SlotIn(Request):
    room_id: UUID
    specialist_id: UUID
    service_id: UUID
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    capacity: Annotated[int, Field(le=MAX_CAPACITY)]


class CapacityIn(Request):
    capacity: Annotated[int, Field(le=MAX_CAPACITY)]


class RoomIn(Request):
    name: Name
    description: Note | None = None


class SpecialistIn(Request):
    full_name: Name
    phone: Phone
    public_bio: Note | None = None


class ServiceIn(Request):
    name: Name
    price_amount: Amount
    description: Note | None = None


class ScheduleRuleFields(Request):
    """Время — местное время центра (ADR-0029), `weekday` — 0 (понедельник) … 6."""

    room_id: UUID
    specialist_id: UUID
    service_id: UUID
    weekday: int
    start_time: time
    end_time: time
    capacity: Annotated[int, Field(le=MAX_CAPACITY)]
    valid_until: date | None = None


class ScheduleRuleIn(ScheduleRuleFields):
    valid_from: date


class ScheduleRuleReplacementIn(ScheduleRuleFields):
    """Новое правило действует с `date_from`, старое — по день до неё (ADR-0053)."""

    date_from: date


class ScheduleRuleEndIn(Request):
    """С `date_from` правило не действует; не раньше сегодняшней даты центра."""

    date_from: date


class ScheduleExceptionIn(Request):
    """Нужен хотя бы один из `specialist_id` и `room_id`."""

    date_from: date
    date_to: date
    specialist_id: UUID | None = None
    room_id: UUID | None = None
    reason: Note | None = None


class RoomOut(Response):
    """`deleted_at` заполнен только в `GET /catalog?with_deleted=true` (ADR-0053)."""

    name: str
    description: str | None
    deleted_at: datetime | None


class SpecialistOut(Response):
    full_name: str
    phone: str
    public_bio: str | None
    deleted_at: datetime | None


class ServiceOut(Response):
    name: str
    description: str | None
    price_amount: int
    deleted_at: datetime | None


class SpecialistServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    specialist_id: UUID
    service_id: UUID


class RoomSpecialistOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    room_id: UUID
    specialist_id: UUID


class CatalogOut(BaseModel):
    """`timezone` — часовой пояс центра (IANA, например `Europe/Moscow`): в нём интерфейс
    показывает время и делит слоты по дням (ADR-0029, ADR-0052)."""

    model_config = ConfigDict(from_attributes=True)

    timezone: str
    rooms: list[RoomOut]
    specialists: list[SpecialistOut]
    services: list[ServiceOut]
    specialist_services: list[SpecialistServiceOut]
    room_specialists: list[RoomSpecialistOut]


class ClientBriefOut(BaseModel):
    """Клиент в списках: заявки, брони слота."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    phone: str
    anonymized_at: datetime | None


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
    created_by_operator_id: UUID | None


class OperatorBriefOut(BaseModel):
    """Оператор в списках: кто внёс заявку (ADR-0060)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str


class InquiryEntryOut(InquiryOut):
    client: ClientBriefOut | None
    created_by_operator: OperatorBriefOut | None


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


class SlotSummaryOut(SlotOut):
    """`occupied` — брони, занимающие места; `unmarked` — не отмеченные после конца слота."""

    occupied: int
    needs_attention: int
    unmarked: int


class ScheduleRuleOut(Response):
    room_id: UUID
    specialist_id: UUID
    service_id: UUID
    weekday: int
    start_time: time
    end_time: time
    capacity: int
    valid_from: date
    valid_until: date | None
    deleted_at: datetime | None


class ScheduleRuleChangeOut(BaseModel):
    """`ended` — правило, переставшее действовать (удалено целиком, если не успело
    начаться), `rule` — новое правило, `created_slots` — его слоты до горизонта
    генерации, `deleted_slots` — будущие слоты без броней старого правила, `kept_slots` —
    его будущие слоты с бронями: их разбирает оператор (ADR-0053)."""

    model_config = ConfigDict(from_attributes=True)

    ended: ScheduleRuleOut | None
    rule: ScheduleRuleOut | None
    created_slots: list[SlotOut]
    deleted_slots: list[SlotOut]
    kept_slots: list[SlotSummaryOut]


class ScheduleExceptionOut(Response):
    date_from: date
    date_to: date
    specialist_id: UUID | None
    room_id: UUID | None
    reason: str | None


class ScheduleExceptionChangeOut(BaseModel):
    """`affected_slots` — будущие активные слоты в периоде исключения: генерация их не
    отменяет, отменяет оператор (ADR-0030, ADR-0053)."""

    model_config = ConfigDict(from_attributes=True)

    exception: ScheduleExceptionOut
    affected_slots: list[SlotSummaryOut]


class BookingOut(Response):
    client_id: UUID
    slot_id: UUID
    inquiry_id: UUID | None
    status: BookingStatus
    price_amount: int
    discount_type: DiscountType | None
    discount_value: int | None
    total_amount: int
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


class SlotBookingOut(BookingOut):
    client: ClientBriefOut | None
    unmarked: bool


class SlotDetailsOut(SlotOut):
    bookings: list[SlotBookingOut]


class ClientBookingOut(BookingOut):
    slot: SlotOut


class AlertsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    new_inquiries: int
    overdue_inquiries: int
    needs_attention_bookings: int
    unmarked_bookings: int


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
