from types import TracebackType
from typing import Protocol, Self

from base_of_wellness.ports.repositories import (
    BookingRepository,
    ClientRepository,
    InquiryRepository,
    PaymentRepository,
    RejectionRepository,
    RoomRepository,
    ServiceRepository,
    SlotRepository,
    SpecialistRepository,
    VisitRepository,
)


class UnitOfWork(Protocol):
    """Транзакция сценария. Выход из блока без commit() откатывает изменения (ADR-0032)."""

    @property
    def slots(self) -> SlotRepository: ...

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

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...
