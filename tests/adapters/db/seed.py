from dataclasses import dataclass, fields
from datetime import date, time, timedelta
from typing import Any, cast

from sqlalchemy import Table, insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from base_of_wellness.adapters.db.tables import (
    ClientRow,
    EntityRow,
    OperatorRow,
    RoomRow,
    ScheduleRuleRow,
    ServiceRow,
    SlotRow,
    SpecialistRow,
)
from base_of_wellness.domain import (
    Client,
    Entity,
    Operator,
    Room,
    ScheduleRule,
    Service,
    Slot,
    Specialist,
    utcnow,
)

_ROWS: dict[type[Entity], type[EntityRow]] = {
    Client: ClientRow,
    Operator: OperatorRow,
    Room: RoomRow,
    ScheduleRule: ScheduleRuleRow,
    Service: ServiceRow,
    Slot: SlotRow,
    Specialist: SpecialistRow,
}


async def insert_all(factory: async_sessionmaker[AsyncSession], *entities: Entity) -> None:
    """Вставка в обход сценариев, в том числе сущностей без репозитория в порту."""
    async with factory.begin() as session:
        for entity in entities:
            table = cast(Table, _ROWS[type(entity)].__table__)
            values: dict[str, Any] = {f.name: getattr(entity, f.name) for f in fields(entity)}
            await session.execute(insert(table).values(values))


@dataclass
class Catalog:
    operator: Operator
    room: Room
    specialist: Specialist
    service: Service
    rule: ScheduleRule
    slot: Slot
    client: Client

    def slot_like(self, **changes: Any) -> Slot:
        """Ещё один слот того же зала, специалиста и услуги."""
        values: dict[str, Any] = {
            "room_id": self.room.id,
            "specialist_id": self.specialist.id,
            "service_id": self.service.id,
            "starts_at": self.slot.starts_at,
            "ends_at": self.slot.ends_at,
            "capacity": self.slot.capacity,
        }
        return Slot(**(values | changes))


async def seed_catalog(factory: async_sessionmaker[AsyncSession], *, capacity: int = 5) -> Catalog:
    operator = Operator(full_name="Оператор")
    room = Room(name="Зал")
    specialist = Specialist(full_name="Специалист", phone="+79990000001")
    service = Service(name="Массаж", price_amount=150_00)
    rule = ScheduleRule(
        room_id=room.id,
        specialist_id=specialist.id,
        service_id=service.id,
        weekday=0,
        start_time=time(10),
        end_time=time(11),
        capacity=capacity,
        valid_from=date(2026, 1, 1),
    )
    start = utcnow() + timedelta(days=1)
    slot = Slot(
        room_id=room.id,
        specialist_id=specialist.id,
        service_id=service.id,
        starts_at=start,
        ends_at=start + timedelta(hours=1),
        capacity=capacity,
    )
    client = Client(full_name="Клиент", phone="+79990000002")
    await insert_all(factory, operator, room, specialist, service, rule, slot, client)
    return Catalog(operator, room, specialist, service, rule, slot, client)
