from datetime import date, timedelta

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from base_of_wellness.adapters.db import SqlUnitOfWork
from base_of_wellness.domain import Booking, BookingStatus, Client, Inquiry, utcnow

from .seed import seed_catalog


async def test_get_by_phone_skips_anonymized_client(uow: SqlUnitOfWork) -> None:
    anonymized = Client(full_name="Анна", phone="+79991112233")
    anonymized.anonymize()
    async with uow:
        await uow.clients.add(anonymized)
        await uow.commit()

    async with uow:
        assert await uow.clients.get_by_phone("+79991112233") is None


async def test_deleted_slot_is_hidden_from_get_but_listed_for_generation(
    session_factory: async_sessionmaker[AsyncSession], uow: SqlUnitOfWork
) -> None:
    catalog = await seed_catalog(session_factory)
    day = date(2026, 10, 12)
    slot = catalog.slot_like(schedule_rule_id=catalog.rule.id, local_date=day)
    slot.deleted_at = utcnow()
    async with uow:
        await uow.slots.add(slot)
        await uow.commit()

    async with uow:
        assert await uow.slots.get_for_update(slot.id) is None
        listed = await uow.slots.list_generated(date_from=day, date_to=day)
    assert [s.id for s in listed] == [slot.id]


async def test_count_occupying_counts_active_and_needs_attention_only(
    session_factory: async_sessionmaker[AsyncSession], uow: SqlUnitOfWork
) -> None:
    catalog = await seed_catalog(session_factory)
    async with uow:
        for status in BookingStatus:
            await uow.bookings.add(
                Booking(
                    client_id=catalog.client.id,
                    slot_id=catalog.slot.id,
                    price_amount=150_00,
                    created_by_operator_id=catalog.operator.id,
                    status=status,
                )
            )
        await uow.commit()

    async with uow:
        assert await uow.bookings.count_occupying(catalog.slot.id) == 2


async def test_list_new_for_update_respects_created_before(
    session_factory: async_sessionmaker[AsyncSession], uow: SqlUnitOfWork
) -> None:
    catalog = await seed_catalog(session_factory)
    now = utcnow()
    old = Inquiry(client_id=catalog.client.id, created_at=now - timedelta(days=2))
    fresh = Inquiry(client_id=catalog.client.id, created_at=now)
    async with uow:
        await uow.inquiries.add(old)
        await uow.inquiries.add(fresh)
        await uow.commit()

    async with uow:
        found = await uow.inquiries.list_new_for_update(created_before=now - timedelta(days=1))
    assert [i.id for i in found] == [old.id]
