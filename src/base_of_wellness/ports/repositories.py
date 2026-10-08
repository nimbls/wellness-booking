from collections.abc import Collection
from datetime import date, datetime
from typing import Protocol
from uuid import UUID

from base_of_wellness.domain import (
    Booking,
    BookingStatus,
    Client,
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

# Чтение не возвращает удалённые записи (ADR-0016). get_for_update держит запись
# заблокированной до конца транзакции (ADR-0032).


class SlotRepository(Protocol):
    async def get(self, slot_id: UUID) -> Slot | None: ...

    async def list_by_ids(self, slot_ids: Collection[UUID]) -> list[Slot]: ...

    async def get_for_update(self, slot_id: UUID) -> Slot | None: ...

    async def add(self, slot: Slot) -> None: ...

    async def update(self, slot: Slot) -> None: ...

    async def list_generated(self, *, date_from: date, date_to: date) -> list[Slot]:
        """Слоты правил расписания с `local_date` в периоде включительно, в любом статусе,
        включая удалённые: они тоже занимают ключ «правило + дата» (ADR-0030, ADR-0041)."""
        ...

    async def list_starting_between(
        self, *, starts_from: datetime, starts_before: datetime
    ) -> list[Slot]:
        """Слоты в любом статусе с `starts_from <= starts_at < starts_before`."""
        ...

    async def list_for_update_by_rule(self, rule_id: UUID, *, date_from: date) -> list[Slot]:
        """Слоты правила `rule_id` с `local_date` не раньше `date_from`, в любом статусе."""
        ...

    async def last_generated_date(self) -> date | None:
        """Самая поздняя `local_date` среди слотов правил, включая удалённые: до неё
        расписание уже сгенерировано (ADR-0053)."""
        ...


class ScheduleRuleRepository(Protocol):
    async def get_for_update(self, rule_id: UUID) -> ScheduleRule | None: ...

    async def add(self, rule: ScheduleRule) -> None: ...

    async def update(self, rule: ScheduleRule) -> None: ...

    async def list_valid_between(self, *, date_from: date, date_to: date) -> list[ScheduleRule]:
        """Правила, действующие хотя бы в один день периода включительно."""
        ...

    async def list(self) -> list[ScheduleRule]: ...


class ScheduleExceptionRepository(Protocol):
    async def get_for_update(self, exception_id: UUID) -> ScheduleException | None: ...

    async def add(self, exception: ScheduleException) -> None: ...

    async def update(self, exception: ScheduleException) -> None: ...

    async def list_overlapping(self, *, date_from: date, date_to: date) -> list[ScheduleException]:
        """Исключения, задевающие хотя бы один день периода включительно."""
        ...

    async def list(self) -> list[ScheduleException]: ...


class SpecialistServiceRepository(Protocol):
    async def add(self, link: SpecialistService) -> None: ...

    async def update(self, link: SpecialistService) -> None: ...

    async def list(self) -> list[SpecialistService]: ...


class RoomSpecialistRepository(Protocol):
    async def add(self, link: RoomSpecialist) -> None: ...

    async def update(self, link: RoomSpecialist) -> None: ...

    async def list(self) -> list[RoomSpecialist]: ...


class BookingRepository(Protocol):
    async def get(self, booking_id: UUID) -> Booking | None: ...

    async def get_for_update(self, booking_id: UUID) -> Booking | None: ...

    async def add(self, booking: Booking) -> None: ...

    async def update(self, booking: Booking) -> None: ...

    async def count_occupying(self, slot_id: UUID) -> int: ...

    async def list_for_update_by_slot(self, slot_id: UUID) -> list[Booking]: ...

    async def list_by_slots(self, slot_ids: Collection[UUID]) -> list[Booking]: ...

    async def list_by_client(self, client_id: UUID) -> list[Booking]: ...

    async def list_by_statuses(self, statuses: Collection[BookingStatus]) -> list[Booking]: ...


class ClientRepository(Protocol):
    async def get(self, client_id: UUID) -> Client | None: ...

    async def list_by_ids(self, client_ids: Collection[UUID]) -> list[Client]:
        """Клиенты по идентификаторам, обезличенные тоже: у них остаются брони (ADR-0016)."""
        ...

    async def get_for_update(self, client_id: UUID) -> Client | None: ...

    async def get_by_phone(self, phone: str) -> Client | None:
        """Клиент с нормализованным телефоном `phone`, обезличенные не ищутся (ADR-0016)."""
        ...

    async def search(
        self, *, phone_part: str | None, name_parts: Collection[str], limit: int, offset: int = 0
    ) -> list[Client]:
        """Не больше `limit` клиентов по алфавиту `full_name` после первых `offset`,
        обезличенные не ищутся. В телефоне есть цифры `phone_part`; каждая из
        `name_parts` — в нижнем регистре, «ё» заменена на «е» — входит в `full_name`,
        приведённое так же. Без условий — все клиенты (ADR-0055, ADR-0059)."""
        ...

    async def add(self, client: Client) -> None: ...

    async def update(self, client: Client) -> None: ...


class ServiceRepository(Protocol):
    async def get(self, service_id: UUID) -> Service | None: ...

    async def get_for_update(self, service_id: UUID) -> Service | None: ...

    async def add(self, service: Service) -> None: ...

    async def update(self, service: Service) -> None: ...

    async def list(self, *, with_deleted: bool = False) -> list[Service]:
        """С `with_deleted` — и удалённые: на них ссылаются прошлые слоты (ADR-0053)."""
        ...


class SpecialistRepository(Protocol):
    async def get(self, specialist_id: UUID) -> Specialist | None: ...

    async def get_for_update(self, specialist_id: UUID) -> Specialist | None: ...

    async def add(self, specialist: Specialist) -> None: ...

    async def update(self, specialist: Specialist) -> None: ...

    async def list(self, *, with_deleted: bool = False) -> list[Specialist]:
        """С `with_deleted` — и удалённые: на них ссылаются прошлые слоты (ADR-0053)."""
        ...


class RoomRepository(Protocol):
    async def get(self, room_id: UUID) -> Room | None: ...

    async def get_for_update(self, room_id: UUID) -> Room | None: ...

    async def add(self, room: Room) -> None: ...

    async def update(self, room: Room) -> None: ...

    async def list(self, *, with_deleted: bool = False) -> list[Room]:
        """С `with_deleted` — и удалённые: на них ссылаются прошлые слоты (ADR-0053)."""
        ...


class InquiryRepository(Protocol):
    async def get_for_update(self, inquiry_id: UUID) -> Inquiry | None: ...

    async def add(self, inquiry: Inquiry) -> None: ...

    async def list_new_for_update(self, *, created_before: datetime) -> list[Inquiry]:
        """Заявки в статусе `new`, созданные не позже `created_before`."""
        ...

    async def update(self, inquiry: Inquiry) -> None: ...

    async def list_by_statuses(
        self,
        statuses: Collection[InquiryStatus],
        *,
        created_from: datetime | None = None,
        created_before: datetime | None = None,
    ) -> list[Inquiry]:
        """Заявки в статусах `statuses`; границы `created_at` — `[created_from, created_before)`,
        пустая граница не ограничивает."""
        ...


class VisitRepository(Protocol):
    async def add(self, visit: Visit) -> None: ...

    async def exists_for_booking(self, booking_id: UUID) -> bool: ...


class RejectionRepository(Protocol):
    async def add(self, rejection: Rejection) -> None: ...


class OperatorRepository(Protocol):
    async def list_by_ids(self, operator_ids: Collection[UUID]) -> list[Operator]:
        """Операторы по идентификаторам, удалённые тоже: авторство остаётся (ADR-0060)."""
        ...


class PaymentRepository(Protocol):
    async def add(self, payment: Payment) -> None: ...

    async def list_by_booking(self, booking_id: UUID) -> list[Payment]: ...
