"""Журнал доступа операторов в PostgreSQL (ADR-0051)."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import delete, insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from base_of_wellness.adapters.db.tables import AccessLogEntryRow


class SqlAccessLog:
    """Пишет в своей транзакции, отдельно от единицы работы сценария: запись остаётся,
    даже если сценарий откатился."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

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
        async with self._session_factory() as session, session.begin():
            await session.execute(
                insert(AccessLogEntryRow).values(
                    id=uuid4(),
                    at=at,
                    operator_id=operator_id,
                    method=method,
                    path=path,
                    query=query,
                    status_code=status_code,
                    ip=ip,
                    user_agent=user_agent,
                )
            )

    async def purge_before(self, moment: datetime) -> int:
        """Удаляет записи раньше `moment`, возвращает их число."""
        async with self._session_factory() as session, session.begin():
            purged = await session.scalars(
                delete(AccessLogEntryRow)
                .where(AccessLogEntryRow.at < moment)
                .returning(AccessLogEntryRow.id)
            )
            return len(purged.all())
