from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from base_of_wellness.adapters.db import SqlUnitOfWork
from base_of_wellness.application.errors import Conflict
from base_of_wellness.domain import Booking, Client

from .seed import seed_catalog


async def test_committed_entity_is_read_back_equal(uow: SqlUnitOfWork) -> None:
    client = Client(
        full_name="Анна",
        phone="+79991112233",
        socials={"telegram": "@anna"},
        health_notes="аллергия",
    )
    async with uow:
        await uow.clients.add(client)
        await uow.commit()

    async with uow:
        assert await uow.clients.get(client.id) == client


async def test_exit_without_commit_rolls_back(uow: SqlUnitOfWork) -> None:
    client = Client(full_name="Анна", phone="+79991112233")
    async with uow:
        await uow.clients.add(client)

    async with uow:
        assert await uow.clients.get(client.id) is None


async def test_duplicate_phone_raises_conflict(uow: SqlUnitOfWork) -> None:
    async with uow:
        await uow.clients.add(Client(full_name="Анна", phone="+79991112233"))
        await uow.commit()

    with pytest.raises(Conflict):
        async with uow:
            await uow.clients.add(Client(full_name="Анна", phone="+79991112233"))


async def test_duplicate_slot_of_rule_and_date_raises_conflict(
    session_factory: async_sessionmaker[AsyncSession], uow: SqlUnitOfWork
) -> None:
    catalog = await seed_catalog(session_factory)
    day = date(2026, 10, 12)
    async with uow:
        await uow.slots.add(catalog.slot_like(schedule_rule_id=catalog.rule.id, local_date=day))
        await uow.commit()

    with pytest.raises(Conflict):
        async with uow:
            await uow.slots.add(catalog.slot_like(schedule_rule_id=catalog.rule.id, local_date=day))


async def test_check_violation_is_not_conflict(
    session_factory: async_sessionmaker[AsyncSession], uow: SqlUnitOfWork
) -> None:
    catalog = await seed_catalog(session_factory)
    booking = Booking(
        client_id=catalog.client.id,
        slot_id=catalog.slot.id,
        price_amount=100_00,
        created_by_operator_id=catalog.operator.id,
    )
    booking.price_amount = -1  # в обход домена: срабатывает CHECK из ADR-0027

    with pytest.raises(IntegrityError) as raised:
        async with uow:
            await uow.bookings.add(booking)
    assert not isinstance(raised.value, Conflict)
