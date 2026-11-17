"""Токены и приглашения операторов в PostgreSQL (ADR-0063)."""

from dataclasses import fields
from datetime import datetime
from typing import cast
from uuid import UUID, uuid4

from sqlalchemy import Table, func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from base_of_wellness.adapters.db.tables import (
    OperatorInvitationRow,
    OperatorRow,
    OperatorTokenRow,
)
from base_of_wellness.domain import Operator, OperatorRole


class SqlOperatorAccess:
    """Каждый вызов — своя транзакция: это не сценарии модуля, а служебные записи
    транспорта, как журнал доступа (ADR-0051)."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def operator_for_token(self, token_hash: str) -> UUID | None:
        query = (
            select(OperatorTokenRow.operator_id)
            .join(OperatorRow, OperatorRow.id == OperatorTokenRow.operator_id)
            .where(
                OperatorTokenRow.token_hash == token_hash,
                OperatorTokenRow.revoked_at.is_(None),
                OperatorRow.is_active.is_(True),
                OperatorRow.deleted_at.is_(None),
            )
        )
        async with self._session_factory() as session:
            return (await session.execute(query)).scalar_one_or_none()

    async def get_operator(self, operator_id: UUID) -> Operator | None:
        columns = cast(Table, OperatorRow.__table__).c
        query = select(*columns).where(
            OperatorRow.id == operator_id, OperatorRow.deleted_at.is_(None)
        )
        async with self._session_factory() as session:
            row = (await session.execute(query)).mappings().one_or_none()
        return (
            None
            if row is None
            else Operator(**{column.name: row[column.name] for column in columns})
        )

    async def set_role(self, operator_id: UUID, role: OperatorRole, *, at: datetime) -> bool:
        async with self._session_factory() as session, session.begin():
            found = await session.execute(
                update(OperatorRow)
                .where(OperatorRow.id == operator_id, OperatorRow.deleted_at.is_(None))
                .values(role=role, updated_at=at)
                .returning(OperatorRow.id)
            )
            return found.scalar_one_or_none() is not None

    async def create_invitation(
        self, *, code_hash: str, created_at: datetime, expires_at: datetime
    ) -> None:
        async with self._session_factory() as session, session.begin():
            await session.execute(
                insert(OperatorInvitationRow).values(
                    id=uuid4(), code_hash=code_hash, created_at=created_at, expires_at=expires_at
                )
            )

    async def accept_invitation(
        self, *, code_hash: str, operator: Operator, token_hash: str, at: datetime
    ) -> bool:
        async with self._session_factory() as session, session.begin():
            # Блокировка строки: два одновременных принятия одного кода не заведут двух
            # операторов — второе увидит `accepted_at` и получит отказ.
            invitation_id = (
                await session.execute(
                    select(OperatorInvitationRow.id)
                    .where(
                        OperatorInvitationRow.code_hash == code_hash,
                        OperatorInvitationRow.accepted_at.is_(None),
                        OperatorInvitationRow.expires_at > at,
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if invitation_id is None:
                return False
            await session.execute(
                insert(OperatorRow).values(
                    {field.name: getattr(operator, field.name) for field in fields(operator)}
                )
            )
            await session.execute(
                insert(OperatorTokenRow).values(
                    id=uuid4(), operator_id=operator.id, token_hash=token_hash, created_at=at
                )
            )
            await session.execute(
                update(OperatorInvitationRow)
                .where(OperatorInvitationRow.id == invitation_id)
                .values(accepted_at=at, operator_id=operator.id)
            )
            return True

    async def add_token(self, *, operator_id: UUID, token_hash: str, at: datetime) -> bool:
        async with self._session_factory() as session, session.begin():
            added = await session.execute(
                pg_insert(OperatorTokenRow)
                .values(id=uuid4(), operator_id=operator_id, token_hash=token_hash, created_at=at)
                .on_conflict_do_nothing(index_elements=[OperatorTokenRow.token_hash])
                .returning(OperatorTokenRow.id)
            )
            return added.scalar_one_or_none() is not None

    async def list_operators(self) -> list[tuple[Operator, int]]:
        active = (
            select(func.count())
            .where(
                OperatorTokenRow.operator_id == OperatorRow.id,
                OperatorTokenRow.revoked_at.is_(None),
            )
            .scalar_subquery()
        )
        columns = cast(Table, OperatorRow.__table__).c
        query = (
            select(*columns, active.label("active_tokens"))
            .where(OperatorRow.deleted_at.is_(None))
            .order_by(OperatorRow.full_name, OperatorRow.id)
        )
        async with self._session_factory() as session:
            rows = (await session.execute(query)).mappings().all()
        return [
            (
                Operator(**{column.name: row[column.name] for column in columns}),
                row["active_tokens"],
            )
            for row in rows
        ]

    async def revoke_operator(self, operator_id: UUID, *, at: datetime) -> int | None:
        async with self._session_factory() as session, session.begin():
            found = await session.execute(
                update(OperatorRow)
                .where(OperatorRow.id == operator_id, OperatorRow.deleted_at.is_(None))
                .values(is_active=False, updated_at=at)
                .returning(OperatorRow.id)
            )
            if found.scalar_one_or_none() is None:
                return None
            revoked = await session.scalars(
                update(OperatorTokenRow)
                .where(
                    OperatorTokenRow.operator_id == operator_id,
                    OperatorTokenRow.revoked_at.is_(None),
                )
                .values(revoked_at=at)
                .returning(OperatorTokenRow.id)
            )
            return len(revoked.all())
