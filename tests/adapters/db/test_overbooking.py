"""Защита от перебронирования слота при конкурентной записи (roadmap, этап 3)."""

import asyncio

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from base_of_wellness.adapters.db import SqlUnitOfWork
from base_of_wellness.application.booking import book_slot
from base_of_wellness.domain import Booking, CapacityExceeded

from .seed import seed_catalog


async def test_parallel_booking_waits_for_slot_lock_and_sees_full_slot(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    catalog = await seed_catalog(session_factory, capacity=1)
    holder = SqlUnitOfWork(session_factory)

    async with holder:
        slot = await holder.slots.get_for_update(catalog.slot.id)
        assert slot is not None
        rival = asyncio.create_task(
            book_slot(
                SqlUnitOfWork(session_factory),
                operator_id=catalog.operator.id,
                client_id=catalog.client.id,
                slot_id=slot.id,
            )
        )
        await asyncio.sleep(0.5)
        assert not rival.done(), "вторая запись не ждёт блокировки слота"
        await holder.bookings.add(
            Booking(
                client_id=catalog.client.id,
                slot_id=slot.id,
                price_amount=150_00,
                created_by_operator_id=catalog.operator.id,
            )
        )
        await holder.commit()

    with pytest.raises(CapacityExceeded):
        await rival

    async with holder:
        assert await holder.bookings.count_occupying(catalog.slot.id) == 1
