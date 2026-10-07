from dataclasses import dataclass

from base_of_wellness.domain import Room, RoomSpecialist, Service, Specialist, SpecialistService
from base_of_wellness.ports import UnitOfWork


@dataclass(frozen=True, kw_only=True)
class Catalog:
    """Залы, специалисты, услуги и связи между ними (ADR-0031)."""

    rooms: list[Room]
    specialists: list[Specialist]
    services: list[Service]
    specialist_services: list[SpecialistService]
    room_specialists: list[RoomSpecialist]


async def get_catalog(uow: UnitOfWork) -> Catalog:
    """Оператор получает справочники для расписания и форм. Ничего не меняет (ADR-0048)."""
    async with uow:
        return Catalog(
            rooms=sorted(await uow.rooms.list(), key=lambda room: room.name),
            specialists=sorted(await uow.specialists.list(), key=lambda s: s.full_name),
            services=sorted(await uow.services.list(), key=lambda service: service.name),
            specialist_services=await uow.specialist_services.list(),
            room_specialists=await uow.room_specialists.list(),
        )
