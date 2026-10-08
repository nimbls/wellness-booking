from types import TracebackType
from typing import Self

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from base_of_wellness.adapters.db.repositories import (
    SqlBookingRepository,
    SqlClientRepository,
    SqlInquiryRepository,
    SqlOperatorRepository,
    SqlPaymentRepository,
    SqlRejectionRepository,
    SqlRoomRepository,
    SqlRoomSpecialistRepository,
    SqlScheduleExceptionRepository,
    SqlScheduleRuleRepository,
    SqlServiceRepository,
    SqlSlotRepository,
    SqlSpecialistRepository,
    SqlSpecialistServiceRepository,
    SqlVisitRepository,
)
from base_of_wellness.application.errors import Conflict

_UNIQUE_VIOLATION = "23505"


class SqlUnitOfWork:
    """Транзакция сценария в PostgreSQL (ADR-0032).

    Каждый вход в блок открывает новую сессию; выход без commit() откатывает её.
    Нарушение уникального индекса выходит из блока как Conflict (ADR-0043).
    Фабрику сессий с движком и строкой подключения создаёт точка сборки.
    """

    slots: SqlSlotRepository
    schedule_rules: SqlScheduleRuleRepository
    schedule_exceptions: SqlScheduleExceptionRepository
    specialist_services: SqlSpecialistServiceRepository
    room_specialists: SqlRoomSpecialistRepository
    bookings: SqlBookingRepository
    clients: SqlClientRepository
    services: SqlServiceRepository
    specialists: SqlSpecialistRepository
    rooms: SqlRoomRepository
    inquiries: SqlInquiryRepository
    visits: SqlVisitRepository
    rejections: SqlRejectionRepository
    payments: SqlPaymentRepository
    operators: SqlOperatorRepository

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None

    async def __aenter__(self) -> Self:
        session = self._session_factory()
        self._session = session
        self.slots = SqlSlotRepository(session)
        self.schedule_rules = SqlScheduleRuleRepository(session)
        self.schedule_exceptions = SqlScheduleExceptionRepository(session)
        self.specialist_services = SqlSpecialistServiceRepository(session)
        self.room_specialists = SqlRoomSpecialistRepository(session)
        self.bookings = SqlBookingRepository(session)
        self.clients = SqlClientRepository(session)
        self.services = SqlServiceRepository(session)
        self.specialists = SqlSpecialistRepository(session)
        self.rooms = SqlRoomRepository(session)
        self.inquiries = SqlInquiryRepository(session)
        self.visits = SqlVisitRepository(session)
        self.rejections = SqlRejectionRepository(session)
        self.payments = SqlPaymentRepository(session)
        self.operators = SqlOperatorRepository(session)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        session, self._session = self._require_session(), None
        try:
            await session.rollback()
        finally:
            await session.close()
        if isinstance(exc, IntegrityError) and _is_unique_violation(exc):
            raise Conflict("Запись уже создана параллельной операцией, повторите") from exc

    async def commit(self) -> None:
        await self._require_session().commit()

    async def rollback(self) -> None:
        await self._require_session().rollback()

    def _require_session(self) -> AsyncSession:
        if self._session is None:
            raise RuntimeError("Единица работы используется вне блока async with")
        return self._session


def _is_unique_violation(error: IntegrityError) -> bool:
    return getattr(error.orig, "sqlstate", None) == _UNIQUE_VIOLATION
