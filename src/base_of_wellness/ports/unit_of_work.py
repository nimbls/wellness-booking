from types import TracebackType
from typing import Protocol, Self

from base_of_wellness.ports.repositories import (
    BookingRepository,
    ClientRepository,
    InquiryRepository,
    OperatorRepository,
    PaymentRepository,
    RejectionRepository,
    RoomRepository,
    RoomSpecialistRepository,
    ScheduleExceptionRepository,
    ScheduleRuleRepository,
    ServiceRepository,
    SlotRepository,
    SpecialistRepository,
    SpecialistServiceRepository,
    VisitRepository,
)


class UnitOfWork(Protocol):
    """Транзакция сценария. Выход из блока без commit() откатывает изменения (ADR-0032)."""

    @property
    def slots(self) -> SlotRepository: ...

    @property
    def schedule_rules(self) -> ScheduleRuleRepository: ...

    @property
    def schedule_exceptions(self) -> ScheduleExceptionRepository: ...

    @property
    def specialist_services(self) -> SpecialistServiceRepository: ...

    @property
    def room_specialists(self) -> RoomSpecialistRepository: ...

    @property
    def bookings(self) -> BookingRepository: ...

    @property
    def clients(self) -> ClientRepository: ...

    @property
    def services(self) -> ServiceRepository: ...

    @property
    def specialists(self) -> SpecialistRepository: ...

    @property
    def rooms(self) -> RoomRepository: ...

    @property
    def inquiries(self) -> InquiryRepository: ...

    @property
    def visits(self) -> VisitRepository: ...

    @property
    def rejections(self) -> RejectionRepository: ...

    @property
    def payments(self) -> PaymentRepository: ...

    @property
    def operators(self) -> OperatorRepository: ...

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...
