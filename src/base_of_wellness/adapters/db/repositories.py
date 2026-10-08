"""Репозитории PostgreSQL. Возвращают доменные объекты, не строки ORM (ADR-0021).

Запись выполняется сразу, без отслеживания изменений: следующий запрос той же
транзакции её видит (ADR-0032).
"""

from collections.abc import Collection
from dataclasses import fields
from datetime import date, datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import ColumnElement, Table, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from base_of_wellness.adapters.db.tables import (
    BookingRow,
    ClientRow,
    EntityRow,
    InquiryRow,
    OperatorRow,
    PaymentRow,
    RejectionRow,
    RoomRow,
    RoomSpecialistRow,
    ScheduleExceptionRow,
    ScheduleRuleRow,
    ServiceRow,
    SlotRow,
    SpecialistRow,
    SpecialistServiceRow,
    VisitRow,
)
from base_of_wellness.domain import (
    OCCUPYING_STATUSES,
    Booking,
    BookingStatus,
    Client,
    Entity,
    Inquiry,
    InquiryStatus,
    Operator,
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


class _Rows[T: Entity]:
    """Отображение сущности на строку таблицы: поля датакласса совпадают с колонками."""

    def __init__(self, session: AsyncSession, row: type[EntityRow], entity: type[T]) -> None:
        self._session = session
        self._table = cast(Table, row.__table__)
        self._entity = entity

    def column(self, name: str) -> ColumnElement[Any]:
        return self._table.c[name]

    @property
    def alive(self) -> ColumnElement[bool]:
        return self.column("deleted_at").is_(None)

    async def get(self, entity_id: UUID, *, for_update: bool = False) -> T | None:
        found = await self.find(self.column("id") == entity_id, for_update=for_update)
        return found[0] if found else None

    async def find(
        self,
        *where: ColumnElement[bool],
        for_update: bool = False,
        with_deleted: bool = False,
        order_by: tuple[ColumnElement[Any], ...] = (),
        limit: int | None = None,
        offset: int = 0,
    ) -> list[T]:
        query = select(self._table).where(*where)
        if not with_deleted:
            query = query.where(self.alive)
        if for_update:
            query = query.with_for_update()
        query = query.order_by(*order_by, self.column("created_at"), self.column("id"))
        if limit is not None:
            query = query.limit(limit)
        if offset:
            query = query.offset(offset)
        result = await self._session.execute(query)
        return [self._entity(**row) for row in result.mappings()]

    async def max(self, name: str) -> Any:
        """Наибольшее значение колонки по всем строкам, включая удалённые."""
        query = select(func.max(self.column(name)))
        return (await self._session.execute(query)).scalar_one()

    async def count(self, *where: ColumnElement[bool]) -> int:
        query = select(func.count()).select_from(self._table).where(self.alive, *where)
        return (await self._session.execute(query)).scalar_one()

    async def add(self, entity: T) -> None:
        await self._session.execute(insert(self._table).values(self._values(entity)))

    async def update(self, entity: T) -> None:
        values = self._values(entity)
        del values["id"]
        await self._session.execute(
            update(self._table).where(self.column("id") == entity.id).values(values)
        )

    @staticmethod
    def _values(entity: Entity) -> dict[str, Any]:
        return {field.name: getattr(entity, field.name) for field in fields(entity)}


class SqlSlotRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, SlotRow, Slot)

    async def get(self, slot_id: UUID) -> Slot | None:
        return await self._rows.get(slot_id)

    async def list_by_ids(self, slot_ids: Collection[UUID]) -> list[Slot]:
        return await self._rows.find(self._rows.column("id").in_(set(slot_ids)))

    async def get_for_update(self, slot_id: UUID) -> Slot | None:
        return await self._rows.get(slot_id, for_update=True)

    async def add(self, slot: Slot) -> None:
        await self._rows.add(slot)

    async def update(self, slot: Slot) -> None:
        await self._rows.update(slot)

    async def list_generated(self, *, date_from: date, date_to: date) -> list[Slot]:
        return await self._rows.find(
            self._rows.column("local_date").between(date_from, date_to),
            with_deleted=True,
        )

    async def list_starting_between(
        self, *, starts_from: datetime, starts_before: datetime
    ) -> list[Slot]:
        starts_at = self._rows.column("starts_at")
        return await self._rows.find(starts_at >= starts_from, starts_at < starts_before)

    async def list_for_update_by_rule(self, rule_id: UUID, *, date_from: date) -> list[Slot]:
        return await self._rows.find(
            self._rows.column("schedule_rule_id") == rule_id,
            self._rows.column("local_date") >= date_from,
            for_update=True,
        )

    async def last_generated_date(self) -> date | None:
        return cast(date | None, await self._rows.max("local_date"))


class SqlScheduleRuleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, ScheduleRuleRow, ScheduleRule)

    async def get_for_update(self, rule_id: UUID) -> ScheduleRule | None:
        return await self._rows.get(rule_id, for_update=True)

    async def add(self, rule: ScheduleRule) -> None:
        await self._rows.add(rule)

    async def update(self, rule: ScheduleRule) -> None:
        await self._rows.update(rule)

    async def list_valid_between(self, *, date_from: date, date_to: date) -> list[ScheduleRule]:
        valid_until = self._rows.column("valid_until")
        return await self._rows.find(
            self._rows.column("valid_from") <= date_to,
            valid_until.is_(None) | (valid_until >= date_from),
        )

    async def list(self) -> list[ScheduleRule]:
        return await self._rows.find()


class SqlScheduleExceptionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, ScheduleExceptionRow, ScheduleException)

    async def get_for_update(self, exception_id: UUID) -> ScheduleException | None:
        return await self._rows.get(exception_id, for_update=True)

    async def add(self, exception: ScheduleException) -> None:
        await self._rows.add(exception)

    async def update(self, exception: ScheduleException) -> None:
        await self._rows.update(exception)

    async def list_overlapping(self, *, date_from: date, date_to: date) -> list[ScheduleException]:
        return await self._rows.find(
            self._rows.column("date_from") <= date_to,
            self._rows.column("date_to") >= date_from,
        )

    async def list(self) -> list[ScheduleException]:
        return await self._rows.find()


class SqlSpecialistServiceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, SpecialistServiceRow, SpecialistService)

    async def add(self, link: SpecialistService) -> None:
        await self._rows.add(link)

    async def update(self, link: SpecialistService) -> None:
        await self._rows.update(link)

    async def list(self) -> list[SpecialistService]:
        return await self._rows.find()


class SqlRoomSpecialistRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, RoomSpecialistRow, RoomSpecialist)

    async def add(self, link: RoomSpecialist) -> None:
        await self._rows.add(link)

    async def update(self, link: RoomSpecialist) -> None:
        await self._rows.update(link)

    async def list(self) -> list[RoomSpecialist]:
        return await self._rows.find()


class SqlBookingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, BookingRow, Booking)

    async def get(self, booking_id: UUID) -> Booking | None:
        return await self._rows.get(booking_id)

    async def get_for_update(self, booking_id: UUID) -> Booking | None:
        return await self._rows.get(booking_id, for_update=True)

    async def add(self, booking: Booking) -> None:
        await self._rows.add(booking)

    async def update(self, booking: Booking) -> None:
        await self._rows.update(booking)

    async def count_occupying(self, slot_id: UUID) -> int:
        """Считать после блокировки слота в той же транзакции (ADR-0032)."""
        return await self._rows.count(
            self._rows.column("slot_id") == slot_id,
            self._rows.column("status").in_(OCCUPYING_STATUSES),
        )

    async def list_for_update_by_slot(self, slot_id: UUID) -> list[Booking]:
        return await self._rows.find(self._rows.column("slot_id") == slot_id, for_update=True)

    async def list_by_slots(self, slot_ids: Collection[UUID]) -> list[Booking]:
        return await self._rows.find(self._rows.column("slot_id").in_(set(slot_ids)))

    async def list_by_client(self, client_id: UUID) -> list[Booking]:
        return await self._rows.find(self._rows.column("client_id") == client_id)

    async def list_by_statuses(self, statuses: Collection[BookingStatus]) -> list[Booking]:
        return await self._rows.find(self._rows.column("status").in_(set(statuses)))


class SqlClientRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, ClientRow, Client)

    async def get(self, client_id: UUID) -> Client | None:
        return await self._rows.get(client_id)

    async def list_by_ids(self, client_ids: Collection[UUID]) -> list[Client]:
        return await self._rows.find(self._rows.column("id").in_(set(client_ids)))

    async def get_for_update(self, client_id: UUID) -> Client | None:
        return await self._rows.get(client_id, for_update=True)

    async def get_by_phone(self, phone: str) -> Client | None:
        found = await self._rows.find(
            self._rows.column("phone") == phone,
            self._rows.column("anonymized_at").is_(None),
        )
        return found[0] if found else None

    async def search(
        self, *, phone_part: str | None, name_parts: Collection[str], limit: int, offset: int = 0
    ) -> list[Client]:
        # Части — только цифры или только буквы (`search_clients`): знаков LIKE в них нет.
        name = func.replace(func.lower(self._rows.column("full_name")), "ё", "е")
        where: list[ColumnElement[bool]] = [self._rows.column("anonymized_at").is_(None)]
        if phone_part is not None:
            where.append(self._rows.column("phone").contains(phone_part))
        where.extend(name.contains(part) for part in name_parts)
        return await self._rows.find(
            *where, order_by=(self._rows.column("full_name"),), limit=limit, offset=offset
        )

    async def add(self, client: Client) -> None:
        await self._rows.add(client)

    async def update(self, client: Client) -> None:
        await self._rows.update(client)


class SqlServiceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, ServiceRow, Service)

    async def get(self, service_id: UUID) -> Service | None:
        return await self._rows.get(service_id)

    async def get_for_update(self, service_id: UUID) -> Service | None:
        return await self._rows.get(service_id, for_update=True)

    async def add(self, service: Service) -> None:
        await self._rows.add(service)

    async def update(self, service: Service) -> None:
        await self._rows.update(service)

    async def list(self, *, with_deleted: bool = False) -> list[Service]:
        return await self._rows.find(with_deleted=with_deleted)


class SqlSpecialistRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, SpecialistRow, Specialist)

    async def get(self, specialist_id: UUID) -> Specialist | None:
        return await self._rows.get(specialist_id)

    async def get_for_update(self, specialist_id: UUID) -> Specialist | None:
        return await self._rows.get(specialist_id, for_update=True)

    async def add(self, specialist: Specialist) -> None:
        await self._rows.add(specialist)

    async def update(self, specialist: Specialist) -> None:
        await self._rows.update(specialist)

    async def list(self, *, with_deleted: bool = False) -> list[Specialist]:
        return await self._rows.find(with_deleted=with_deleted)


class SqlRoomRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, RoomRow, Room)

    async def get(self, room_id: UUID) -> Room | None:
        return await self._rows.get(room_id)

    async def get_for_update(self, room_id: UUID) -> Room | None:
        return await self._rows.get(room_id, for_update=True)

    async def add(self, room: Room) -> None:
        await self._rows.add(room)

    async def update(self, room: Room) -> None:
        await self._rows.update(room)

    async def list(self, *, with_deleted: bool = False) -> list[Room]:
        return await self._rows.find(with_deleted=with_deleted)


class SqlOperatorRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, OperatorRow, Operator)

    async def list_by_ids(self, operator_ids: Collection[UUID]) -> list[Operator]:
        return await self._rows.find(
            self._rows.column("id").in_(set(operator_ids)), with_deleted=True
        )


class SqlInquiryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, InquiryRow, Inquiry)

    async def get_for_update(self, inquiry_id: UUID) -> Inquiry | None:
        return await self._rows.get(inquiry_id, for_update=True)

    async def add(self, inquiry: Inquiry) -> None:
        await self._rows.add(inquiry)

    async def list_new_for_update(self, *, created_before: datetime) -> list[Inquiry]:
        return await self._rows.find(
            self._rows.column("status") == InquiryStatus.NEW,
            self._rows.column("created_at") <= created_before,
            for_update=True,
        )

    async def update(self, inquiry: Inquiry) -> None:
        await self._rows.update(inquiry)

    async def list_by_statuses(
        self,
        statuses: Collection[InquiryStatus],
        *,
        created_from: datetime | None = None,
        created_before: datetime | None = None,
    ) -> list[Inquiry]:
        created_at = self._rows.column("created_at")
        conditions: list[ColumnElement[bool]] = [self._rows.column("status").in_(set(statuses))]
        if created_from is not None:
            conditions.append(created_at >= created_from)
        if created_before is not None:
            conditions.append(created_at < created_before)
        return await self._rows.find(*conditions)


class SqlVisitRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, VisitRow, Visit)

    async def add(self, visit: Visit) -> None:
        await self._rows.add(visit)

    async def exists_for_booking(self, booking_id: UUID) -> bool:
        return await self._rows.count(self._rows.column("booking_id") == booking_id) > 0


class SqlRejectionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, RejectionRow, Rejection)

    async def add(self, rejection: Rejection) -> None:
        await self._rows.add(rejection)


class SqlPaymentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._rows = _Rows(session, PaymentRow, Payment)

    async def add(self, payment: Payment) -> None:
        await self._rows.add(payment)

    async def list_by_booking(self, booking_id: UUID) -> list[Payment]:
        return await self._rows.find(self._rows.column("booking_id") == booking_id)
