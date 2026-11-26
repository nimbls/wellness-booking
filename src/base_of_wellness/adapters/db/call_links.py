"""Ссылки на видеозвонки в PostgreSQL (ADR-0065)."""

from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from base_of_wellness.adapters.call_links import CallLink
from base_of_wellness.adapters.db.tables import CallLinkRow

_COLUMNS = (
    CallLinkRow.id,
    CallLinkRow.created_by_operator_id,
    CallLinkRow.kind,
    CallLinkRow.room,
    CallLinkRow.created_at,
    CallLinkRow.expires_at,
    CallLinkRow.started_at,
    CallLinkRow.ended_at,
)


class SqlCallLinks:
    """Каждый вызов — своя транзакция, как у токенов операторов (ADR-0063)."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def create(self, link: CallLink, *, code_hash: str) -> None:
        async with self._session_factory() as session, session.begin():
            await session.execute(
                insert(CallLinkRow).values(
                    id=link.id,
                    created_by_operator_id=link.created_by_operator_id,
                    kind=link.kind,
                    room=link.room,
                    code_hash=code_hash,
                    created_at=link.created_at,
                    expires_at=link.expires_at,
                )
            )

    async def list_created_by(self, operator_id: UUID, *, limit: int) -> list[CallLink]:
        query = (
            select(*_COLUMNS)
            .where(CallLinkRow.created_by_operator_id == operator_id)
            .order_by(CallLinkRow.created_at.desc(), CallLinkRow.id)
            .limit(limit)
        )
        async with self._session_factory() as session:
            return [_link(row) for row in (await session.execute(query)).mappings()]

    async def get_created_by(self, link_id: UUID, operator_id: UUID) -> CallLink | None:
        async with self._session_factory() as session:
            row = (
                (await session.execute(select(*_COLUMNS).where(*_own(link_id, operator_id))))
                .mappings()
                .one_or_none()
            )
        return None if row is None else _link(row)

    async def enter_by_code(
        self, code_hash: str, *, at: datetime, max_duration: timedelta
    ) -> CallLink | None:
        async with self._session_factory() as session:
            row = (
                (await session.execute(select(*_COLUMNS).where(CallLinkRow.code_hash == code_hash)))
                .mappings()
                .one_or_none()
            )
        link = None if row is None else _link(row)
        return link if link is not None and link.is_open(at, max_duration) else None

    async def enter_as_creator(
        self, link_id: UUID, operator_id: UUID, *, at: datetime, max_duration: timedelta
    ) -> CallLink | None:
        async with self._session_factory() as session, session.begin():
            # Блокировка строки: начало звонка ставится один раз, даже при двух входах сразу.
            row = (
                (
                    await session.execute(
                        select(*_COLUMNS).where(*_own(link_id, operator_id)).with_for_update()
                    )
                )
                .mappings()
                .one_or_none()
            )
            if row is None:
                return None
            link = _link(row)
            if not link.is_open(at, max_duration):
                return link
            if link.started_at is None:
                await session.execute(
                    update(CallLinkRow).where(CallLinkRow.id == link_id).values(started_at=at)
                )
                link = replace(link, started_at=at)
            return link

    async def end(self, link_id: UUID, operator_id: UUID, *, at: datetime) -> CallLink | None:
        async with self._session_factory() as session, session.begin():
            row = (
                (
                    await session.execute(
                        select(*_COLUMNS).where(*_own(link_id, operator_id)).with_for_update()
                    )
                )
                .mappings()
                .one_or_none()
            )
            if row is None:
                return None
            link = _link(row)
            if link.ended_at is None:
                await session.execute(
                    update(CallLinkRow).where(CallLinkRow.id == link_id).values(ended_at=at)
                )
                link = replace(link, ended_at=at)
            return link

    async def end_overdue(self, *, at: datetime, max_duration: timedelta) -> list[CallLink]:
        async with self._session_factory() as session, session.begin():
            rows = await session.execute(
                update(CallLinkRow)
                .where(
                    CallLinkRow.ended_at.is_(None),
                    CallLinkRow.started_at <= at - max_duration,
                )
                .values(ended_at=at)
                .returning(*_COLUMNS)
            )
            return [_link(row) for row in rows.mappings()]


def _own(link_id: UUID, operator_id: UUID) -> tuple[ColumnElement[bool], ...]:
    return CallLinkRow.id == link_id, CallLinkRow.created_by_operator_id == operator_id


def _link(row: Any) -> CallLink:
    return CallLink(**{column.key: row[column.key] for column in _COLUMNS})
