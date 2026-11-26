from collections.abc import Collection
from copy import deepcopy
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from types import TracebackType
from typing import Self
from uuid import UUID, uuid4

from base_of_wellness.adapters.call_links import CallLink
from base_of_wellness.domain import (
    OCCUPYING_STATUSES,
    Booking,
    BookingStatus,
    Client,
    Entity,
    Inquiry,
    InquiryStatus,
    Operator,
    OperatorRole,
    Payment,
    Rejection,
    Room,
    RoomSpecialist,
    ScheduleException,
    ScheduleRule,
    Service,
    Slot,
    Specialist,
    SpecialistService,
    Visit,
)


@dataclass
class MemoryStore:
    """Данные хранилища в памяти. Заменяет БД до этапа 3 (`docs/roadmap.md`)."""

    slots: dict[UUID, Slot] = field(default_factory=dict)
    schedule_rules: dict[UUID, ScheduleRule] = field(default_factory=dict)
    schedule_exceptions: dict[UUID, ScheduleException] = field(default_factory=dict)
    specialist_services: dict[UUID, SpecialistService] = field(default_factory=dict)
    room_specialists: dict[UUID, RoomSpecialist] = field(default_factory=dict)
    bookings: dict[UUID, Booking] = field(default_factory=dict)
    clients: dict[UUID, Client] = field(default_factory=dict)
    services: dict[UUID, Service] = field(default_factory=dict)
    specialists: dict[UUID, Specialist] = field(default_factory=dict)
    rooms: dict[UUID, Room] = field(default_factory=dict)
    inquiries: dict[UUID, Inquiry] = field(default_factory=dict)
    visits: dict[UUID, Visit] = field(default_factory=dict)
    rejections: dict[UUID, Rejection] = field(default_factory=dict)
    payments: dict[UUID, Payment] = field(default_factory=dict)
    operators: dict[UUID, Operator] = field(default_factory=dict)


def _alive[T: Entity](items: dict[UUID, T], item_id: UUID) -> T | None:
    item = items.get(item_id)
    if item is None or item.is_deleted:
        return None
    return item


def _all_alive[T: Entity](items: dict[UUID, T]) -> list[T]:
    return [item for item in items.values() if not item.is_deleted]


def _alive_by_ids[T: Entity](items: dict[UUID, T], item_ids: Collection[UUID]) -> list[T]:
    return [item for item_id in set(item_ids) if (item := _alive(items, item_id)) is not None]


class MemorySlotRepository:
    def __init__(self, items: dict[UUID, Slot]) -> None:
        self._items = items

    async def get(self, slot_id: UUID) -> Slot | None:
        return _alive(self._items, slot_id)

    async def list_by_ids(self, slot_ids: Collection[UUID]) -> list[Slot]:
        return _alive_by_ids(self._items, slot_ids)

    async def get_for_update(self, slot_id: UUID) -> Slot | None:
        return _alive(self._items, slot_id)

    async def add(self, slot: Slot) -> None:
        self._items[slot.id] = slot

    async def update(self, slot: Slot) -> None:
        self._items[slot.id] = slot

    async def list_generated(self, *, date_from: date, date_to: date) -> list[Slot]:
        return [
            slot
            for slot in self._items.values()
            if slot.local_date is not None and date_from <= slot.local_date <= date_to
        ]

    async def list_starting_between(
        self, *, starts_from: datetime, starts_before: datetime
    ) -> list[Slot]:
        return [
            slot
            for slot in self._items.values()
            if not slot.is_deleted and starts_from <= slot.starts_at < starts_before
        ]

    async def list_for_update_by_rule(self, rule_id: UUID, *, date_from: date) -> list[Slot]:
        return [
            slot
            for slot in _all_alive(self._items)
            if slot.schedule_rule_id == rule_id
            and slot.local_date is not None
            and slot.local_date >= date_from
        ]

    async def last_generated_date(self) -> date | None:
        return max(
            (slot.local_date for slot in self._items.values() if slot.local_date is not None),
            default=None,
        )


class MemoryScheduleRuleRepository:
    def __init__(self, items: dict[UUID, ScheduleRule]) -> None:
        self._items = items

    async def get_for_update(self, rule_id: UUID) -> ScheduleRule | None:
        return _alive(self._items, rule_id)

    async def add(self, rule: ScheduleRule) -> None:
        self._items[rule.id] = rule

    async def update(self, rule: ScheduleRule) -> None:
        self._items[rule.id] = rule

    async def list_valid_between(self, *, date_from: date, date_to: date) -> list[ScheduleRule]:
        return [
            rule
            for rule in self._items.values()
            if not rule.is_deleted
            and rule.valid_from <= date_to
            and (rule.valid_until is None or rule.valid_until >= date_from)
        ]

    async def list(self) -> list[ScheduleRule]:
        return _all_alive(self._items)


class MemoryScheduleExceptionRepository:
    def __init__(self, items: dict[UUID, ScheduleException]) -> None:
        self._items = items

    async def get_for_update(self, exception_id: UUID) -> ScheduleException | None:
        return _alive(self._items, exception_id)

    async def add(self, exception: ScheduleException) -> None:
        self._items[exception.id] = exception

    async def update(self, exception: ScheduleException) -> None:
        self._items[exception.id] = exception

    async def list_overlapping(self, *, date_from: date, date_to: date) -> list[ScheduleException]:
        return [
            exc
            for exc in self._items.values()
            if not exc.is_deleted and exc.date_from <= date_to and exc.date_to >= date_from
        ]

    async def list(self) -> list[ScheduleException]:
        return _all_alive(self._items)


class MemorySpecialistServiceRepository:
    def __init__(self, items: dict[UUID, SpecialistService]) -> None:
        self._items = items

    async def add(self, link: SpecialistService) -> None:
        self._items[link.id] = link

    async def update(self, link: SpecialistService) -> None:
        self._items[link.id] = link

    async def list(self) -> list[SpecialistService]:
        return [link for link in self._items.values() if not link.is_deleted]


class MemoryRoomSpecialistRepository:
    def __init__(self, items: dict[UUID, RoomSpecialist]) -> None:
        self._items = items

    async def add(self, link: RoomSpecialist) -> None:
        self._items[link.id] = link

    async def update(self, link: RoomSpecialist) -> None:
        self._items[link.id] = link

    async def list(self) -> list[RoomSpecialist]:
        return [link for link in self._items.values() if not link.is_deleted]


class MemoryBookingRepository:
    def __init__(self, items: dict[UUID, Booking]) -> None:
        self._items = items

    async def get(self, booking_id: UUID) -> Booking | None:
        return _alive(self._items, booking_id)

    async def get_for_update(self, booking_id: UUID) -> Booking | None:
        return _alive(self._items, booking_id)

    async def add(self, booking: Booking) -> None:
        self._items[booking.id] = booking

    async def update(self, booking: Booking) -> None:
        self._items[booking.id] = booking

    async def count_occupying(self, slot_id: UUID) -> int:
        return sum(
            1
            for booking in self._items.values()
            if booking.slot_id == slot_id
            and not booking.is_deleted
            and booking.status in OCCUPYING_STATUSES
        )

    async def list_for_update_by_slot(self, slot_id: UUID) -> list[Booking]:
        return [
            booking
            for booking in self._items.values()
            if booking.slot_id == slot_id and not booking.is_deleted
        ]

    async def list_by_slots(self, slot_ids: Collection[UUID]) -> list[Booking]:
        wanted = set(slot_ids)
        return [booking for booking in _all_alive(self._items) if booking.slot_id in wanted]

    async def list_by_client(self, client_id: UUID) -> list[Booking]:
        return [booking for booking in _all_alive(self._items) if booking.client_id == client_id]

    async def list_by_statuses(self, statuses: Collection[BookingStatus]) -> list[Booking]:
        return [booking for booking in _all_alive(self._items) if booking.status in statuses]


class MemoryOperatorRepository:
    def __init__(self, items: dict[UUID, Operator]) -> None:
        self._items = items

    async def list_by_ids(self, operator_ids: Collection[UUID]) -> list[Operator]:
        return [self._items[i] for i in set(operator_ids) if i in self._items]


class MemoryClientRepository:
    def __init__(self, items: dict[UUID, Client]) -> None:
        self._items = items

    async def get(self, client_id: UUID) -> Client | None:
        return _alive(self._items, client_id)

    async def list_by_ids(self, client_ids: Collection[UUID]) -> list[Client]:
        return _alive_by_ids(self._items, client_ids)

    async def get_for_update(self, client_id: UUID) -> Client | None:
        return _alive(self._items, client_id)

    async def get_by_phone(self, phone: str) -> Client | None:
        for client in self._items.values():
            if client.phone == phone and not client.is_deleted and not client.is_anonymized:
                return client
        return None

    async def search(
        self, *, phone_part: str | None, name_parts: Collection[str], limit: int, offset: int = 0
    ) -> list[Client]:
        found = [
            client
            for client in _all_alive(self._items)
            if not client.is_anonymized
            and (phone_part is None or phone_part in client.phone)
            and all(part in client.full_name.lower().replace("ё", "е") for part in name_parts)
        ]
        return sorted(found, key=lambda c: (c.full_name, c.created_at, c.id))[
            offset : offset + limit
        ]

    async def add(self, client: Client) -> None:
        self._items[client.id] = client

    async def update(self, client: Client) -> None:
        self._items[client.id] = client


class MemoryServiceRepository:
    def __init__(self, items: dict[UUID, Service]) -> None:
        self._items = items

    async def get(self, service_id: UUID) -> Service | None:
        return _alive(self._items, service_id)

    async def get_for_update(self, service_id: UUID) -> Service | None:
        return _alive(self._items, service_id)

    async def add(self, service: Service) -> None:
        self._items[service.id] = service

    async def update(self, service: Service) -> None:
        self._items[service.id] = service

    async def list(self, *, with_deleted: bool = False) -> list[Service]:
        return list(self._items.values()) if with_deleted else _all_alive(self._items)


class MemorySpecialistRepository:
    def __init__(self, items: dict[UUID, Specialist]) -> None:
        self._items = items

    async def get(self, specialist_id: UUID) -> Specialist | None:
        return _alive(self._items, specialist_id)

    async def get_for_update(self, specialist_id: UUID) -> Specialist | None:
        return _alive(self._items, specialist_id)

    async def add(self, specialist: Specialist) -> None:
        self._items[specialist.id] = specialist

    async def update(self, specialist: Specialist) -> None:
        self._items[specialist.id] = specialist

    async def list(self, *, with_deleted: bool = False) -> list[Specialist]:
        return list(self._items.values()) if with_deleted else _all_alive(self._items)


class MemoryRoomRepository:
    def __init__(self, items: dict[UUID, Room]) -> None:
        self._items = items

    async def get(self, room_id: UUID) -> Room | None:
        return _alive(self._items, room_id)

    async def get_for_update(self, room_id: UUID) -> Room | None:
        return _alive(self._items, room_id)

    async def add(self, room: Room) -> None:
        self._items[room.id] = room

    async def update(self, room: Room) -> None:
        self._items[room.id] = room

    async def list(self, *, with_deleted: bool = False) -> list[Room]:
        return list(self._items.values()) if with_deleted else _all_alive(self._items)


class MemoryInquiryRepository:
    def __init__(self, items: dict[UUID, Inquiry]) -> None:
        self._items = items

    async def get_for_update(self, inquiry_id: UUID) -> Inquiry | None:
        return _alive(self._items, inquiry_id)

    async def add(self, inquiry: Inquiry) -> None:
        self._items[inquiry.id] = inquiry

    async def list_new_for_update(self, *, created_before: datetime) -> list[Inquiry]:
        return [
            inquiry
            for inquiry in self._items.values()
            if inquiry.status is InquiryStatus.NEW
            and inquiry.created_at <= created_before
            and not inquiry.is_deleted
        ]

    async def update(self, inquiry: Inquiry) -> None:
        self._items[inquiry.id] = inquiry

    async def list_by_statuses(
        self,
        statuses: Collection[InquiryStatus],
        *,
        created_from: datetime | None = None,
        created_before: datetime | None = None,
    ) -> list[Inquiry]:
        return [
            inquiry
            for inquiry in _all_alive(self._items)
            if inquiry.status in statuses
            and (created_from is None or inquiry.created_at >= created_from)
            and (created_before is None or inquiry.created_at < created_before)
        ]


class MemoryVisitRepository:
    def __init__(self, items: dict[UUID, Visit]) -> None:
        self._items = items

    async def add(self, visit: Visit) -> None:
        self._items[visit.id] = visit

    async def exists_for_booking(self, booking_id: UUID) -> bool:
        return any(
            visit.booking_id == booking_id and not visit.is_deleted
            for visit in self._items.values()
        )


class MemoryRejectionRepository:
    def __init__(self, items: dict[UUID, Rejection]) -> None:
        self._items = items

    async def add(self, rejection: Rejection) -> None:
        self._items[rejection.id] = rejection


class MemoryPaymentRepository:
    def __init__(self, items: dict[UUID, Payment]) -> None:
        self._items = items

    async def add(self, payment: Payment) -> None:
        self._items[payment.id] = payment

    async def list_by_booking(self, booking_id: UUID) -> list[Payment]:
        return [
            payment
            for payment in self._items.values()
            if payment.booking_id == booking_id and not payment.is_deleted
        ]


class MemoryUnitOfWork:
    """Сценарий работает с копией данных; commit() переносит копию в хранилище.

    Блокировок нет: рассчитано на сценарии, идущие по одному.
    """

    slots: MemorySlotRepository
    schedule_rules: MemoryScheduleRuleRepository
    schedule_exceptions: MemoryScheduleExceptionRepository
    specialist_services: MemorySpecialistServiceRepository
    room_specialists: MemoryRoomSpecialistRepository
    bookings: MemoryBookingRepository
    clients: MemoryClientRepository
    services: MemoryServiceRepository
    specialists: MemorySpecialistRepository
    rooms: MemoryRoomRepository
    inquiries: MemoryInquiryRepository
    visits: MemoryVisitRepository
    rejections: MemoryRejectionRepository
    payments: MemoryPaymentRepository
    operators: MemoryOperatorRepository

    def __init__(self, store: MemoryStore) -> None:
        self._store = store
        self._begin()

    async def __aenter__(self) -> Self:
        self._begin()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.rollback()

    async def commit(self) -> None:
        self._store.__dict__.update(deepcopy(self._work).__dict__)
        self._begin()

    async def rollback(self) -> None:
        self._begin()

    def _begin(self) -> None:
        self._work = deepcopy(self._store)
        self.slots = MemorySlotRepository(self._work.slots)
        self.schedule_rules = MemoryScheduleRuleRepository(self._work.schedule_rules)
        self.schedule_exceptions = MemoryScheduleExceptionRepository(self._work.schedule_exceptions)
        self.specialist_services = MemorySpecialistServiceRepository(self._work.specialist_services)
        self.room_specialists = MemoryRoomSpecialistRepository(self._work.room_specialists)
        self.bookings = MemoryBookingRepository(self._work.bookings)
        self.clients = MemoryClientRepository(self._work.clients)
        self.services = MemoryServiceRepository(self._work.services)
        self.specialists = MemorySpecialistRepository(self._work.specialists)
        self.rooms = MemoryRoomRepository(self._work.rooms)
        self.inquiries = MemoryInquiryRepository(self._work.inquiries)
        self.visits = MemoryVisitRepository(self._work.visits)
        self.rejections = MemoryRejectionRepository(self._work.rejections)
        self.payments = MemoryPaymentRepository(self._work.payments)
        self.operators = MemoryOperatorRepository(self._work.operators)


@dataclass(frozen=True)
class MemoryAccessLogEntry:
    at: datetime
    operator_id: UUID
    method: str
    path: str
    query: str | None
    status_code: int
    ip: str | None
    user_agent: str | None


class MemoryAccessLog:
    """Журнал доступа операторов в памяти (ADR-0051)."""

    def __init__(self) -> None:
        self.entries: list[MemoryAccessLogEntry] = []

    async def write(
        self,
        *,
        at: datetime,
        operator_id: UUID,
        method: str,
        path: str,
        query: str | None,
        status_code: int,
        ip: str | None,
        user_agent: str | None,
    ) -> None:
        self.entries.append(
            MemoryAccessLogEntry(at, operator_id, method, path, query, status_code, ip, user_agent)
        )

    async def purge_before(self, moment: datetime) -> int:
        kept = [entry for entry in self.entries if entry.at >= moment]
        purged = len(self.entries) - len(kept)
        self.entries = kept
        return purged


@dataclass
class MemoryOperatorToken:
    operator_id: UUID
    token_hash: str
    created_at: datetime
    revoked_at: datetime | None = None


@dataclass
class MemoryOperatorInvitation:
    code_hash: str
    created_at: datetime
    expires_at: datetime
    accepted_at: datetime | None = None
    operator_id: UUID | None = None


class MemoryOperatorAccess:
    """Токены и приглашения операторов в памяти (ADR-0063). Операторов заводит в
    `MemoryStore`, как их видят сценарии."""

    def __init__(self, store: MemoryStore) -> None:
        self._store = store
        self.tokens: dict[UUID, MemoryOperatorToken] = {}
        self.invitations: dict[UUID, MemoryOperatorInvitation] = {}

    async def operator_for_token(self, token_hash: str) -> UUID | None:
        for token in self.tokens.values():
            if token.token_hash == token_hash and token.revoked_at is None:
                operator = _alive(self._store.operators, token.operator_id)
                if operator is not None and operator.is_active:
                    return operator.id
        return None

    async def get_operator(self, operator_id: UUID) -> Operator | None:
        operator = _alive(self._store.operators, operator_id)
        return None if operator is None else deepcopy(operator)

    async def set_role(self, operator_id: UUID, role: OperatorRole, *, at: datetime) -> bool:
        operator = _alive(self._store.operators, operator_id)
        if operator is None:
            return False
        operator.role = role
        operator.touch(at)
        return True

    async def create_invitation(
        self, *, code_hash: str, created_at: datetime, expires_at: datetime
    ) -> None:
        self.invitations[uuid4()] = MemoryOperatorInvitation(code_hash, created_at, expires_at)

    async def accept_invitation(
        self, *, code_hash: str, operator: Operator, token_hash: str, at: datetime
    ) -> bool:
        for invitation in self.invitations.values():
            if (
                invitation.code_hash == code_hash
                and invitation.accepted_at is None
                and invitation.expires_at > at
            ):
                self._store.operators[operator.id] = deepcopy(operator)
                self.tokens[uuid4()] = MemoryOperatorToken(operator.id, token_hash, at)
                invitation.accepted_at = at
                invitation.operator_id = operator.id
                return True
        return False

    async def add_token(self, *, operator_id: UUID, token_hash: str, at: datetime) -> bool:
        if any(token.token_hash == token_hash for token in self.tokens.values()):
            return False
        self.tokens[uuid4()] = MemoryOperatorToken(operator_id, token_hash, at)
        return True

    async def list_operators(self) -> list[tuple[Operator, int]]:
        operators = sorted(
            _all_alive(self._store.operators),
            key=lambda operator: (operator.full_name, operator.id),
        )
        return [
            (
                deepcopy(operator),
                sum(
                    1
                    for token in self.tokens.values()
                    if token.operator_id == operator.id and token.revoked_at is None
                ),
            )
            for operator in operators
        ]

    async def revoke_operator(self, operator_id: UUID, *, at: datetime) -> int | None:
        operator = _alive(self._store.operators, operator_id)
        if operator is None:
            return None
        operator.is_active = False
        operator.touch(at)
        revoked = 0
        for token in self.tokens.values():
            if token.operator_id == operator_id and token.revoked_at is None:
                token.revoked_at = at
                revoked += 1
        return revoked


class MemoryCallLinks:
    """Ссылки на видеозвонки в памяти (ADR-0065)."""

    def __init__(self) -> None:
        self.links: dict[UUID, tuple[CallLink, str]] = {}

    async def create(self, link: CallLink, *, code_hash: str) -> None:
        self.links[link.id] = (link, code_hash)

    async def list_created_by(self, operator_id: UUID, *, limit: int) -> list[CallLink]:
        own = [
            link for link, _ in self.links.values() if link.created_by_operator_id == operator_id
        ]
        return sorted(own, key=lambda link: (-link.created_at.timestamp(), link.id))[:limit]

    async def enter_by_code(
        self, code_hash: str, *, at: datetime, max_duration: timedelta
    ) -> CallLink | None:
        for link, stored_hash in self.links.values():
            if stored_hash == code_hash and link.is_open(at, max_duration):
                return link
        return None

    async def enter_as_creator(
        self, link_id: UUID, operator_id: UUID, *, at: datetime, max_duration: timedelta
    ) -> CallLink | None:
        link = self._own(link_id, operator_id)
        if link is None or not link.is_open(at, max_duration) or link.started_at is not None:
            return link
        return self._save(replace(link, started_at=at))

    async def get_created_by(self, link_id: UUID, operator_id: UUID) -> CallLink | None:
        return self._own(link_id, operator_id)

    async def end(self, link_id: UUID, operator_id: UUID, *, at: datetime) -> CallLink | None:
        link = self._own(link_id, operator_id)
        if link is None or link.ended_at is not None:
            return link
        return self._save(replace(link, ended_at=at))

    async def end_overdue(self, *, at: datetime, max_duration: timedelta) -> list[CallLink]:
        overdue = [
            link
            for link, _ in self.links.values()
            if link.ended_at is None
            and link.started_at is not None
            and link.started_at <= at - max_duration
        ]
        return [self._save(replace(link, ended_at=at)) for link in overdue]

    def _own(self, link_id: UUID, operator_id: UUID) -> CallLink | None:
        found = self.links.get(link_id)
        if found is None or found[0].created_by_operator_id != operator_id:
            return None
        return found[0]

    def _save(self, link: CallLink) -> CallLink:
        self.links[link.id] = (link, self.links[link.id][1])
        return link
