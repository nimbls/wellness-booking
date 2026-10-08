from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, tzinfo
from uuid import UUID

from base_of_wellness.application.errors import NotFound
from base_of_wellness.domain import (
    Room,
    RoomSpecialist,
    Service,
    SlotStatus,
    Specialist,
    SpecialistService,
    StillInUse,
    utcnow,
)
from base_of_wellness.ports import UnitOfWork

FAR_FUTURE = datetime.max.replace(tzinfo=UTC)


@dataclass(frozen=True, kw_only=True)
class Catalog:
    """Залы, специалисты, услуги и связи между ними (ADR-0031)."""

    rooms: list[Room]
    specialists: list[Specialist]
    services: list[Service]
    specialist_services: list[SpecialistService]
    room_specialists: list[RoomSpecialist]


async def get_catalog(uow: UnitOfWork, *, with_deleted: bool = False) -> Catalog:
    """Оператор получает справочники для расписания и форм. Ничего не меняет (ADR-0048).

    С `with_deleted` — и удалённые залы, специалисты и услуги: на них ссылаются прошлые
    слоты. Связи — только действующие (ADR-0053).
    """
    async with uow:
        return Catalog(
            rooms=sorted(
                await uow.rooms.list(with_deleted=with_deleted), key=lambda room: room.name
            ),
            specialists=sorted(
                await uow.specialists.list(with_deleted=with_deleted), key=lambda s: s.full_name
            ),
            services=sorted(
                await uow.services.list(with_deleted=with_deleted),
                key=lambda service: service.name,
            ),
            specialist_services=await uow.specialist_services.list(),
            room_specialists=await uow.room_specialists.list(),
        )


async def create_room(
    uow: UnitOfWork, *, name: str, description: str | None = None, now: datetime | None = None
) -> Room:
    """Оператор заводит зал (ADR-0053)."""
    now = now or utcnow()
    async with uow:
        room = Room(name=name, description=description, created_at=now, updated_at=now)
        await uow.rooms.add(room)
        await uow.commit()
    return room


async def update_room(
    uow: UnitOfWork,
    *,
    room_id: UUID,
    name: str,
    description: str | None,
    now: datetime | None = None,
) -> Room:
    """Оператор меняет название и описание зала. Слоты ссылаются на зал и не меняются."""
    now = now or utcnow()
    async with uow:
        room = await uow.rooms.get_for_update(room_id)
        if room is None:
            raise NotFound(f"Зал {room_id} не найден")
        room = replace(room, name=name, description=description, updated_at=now)
        await uow.rooms.update(room)
        await uow.commit()
    return room


async def delete_room(
    uow: UnitOfWork, *, room_id: UUID, tz: tzinfo, now: datetime | None = None
) -> None:
    """Оператор удаляет зал, если он не нужен действующим правилам и будущим активным
    слотам; связи зала со специалистами снимаются (ADR-0053)."""
    now = now or utcnow()
    async with uow:
        room = await uow.rooms.get_for_update(room_id)
        if room is None:
            raise NotFound(f"Зал {room_id} не найден")
        await _ensure_not_in_use(uow, field="room_id", item_id=room_id, tz=tz, now=now)
        room.delete(now)
        await uow.rooms.update(room)
        for room_link in await uow.room_specialists.list():
            if room_link.room_id == room_id:
                room_link.delete(now)
                await uow.room_specialists.update(room_link)
        await uow.commit()


async def create_specialist(
    uow: UnitOfWork,
    *,
    full_name: str,
    phone: str,
    public_bio: str | None = None,
    now: datetime | None = None,
) -> Specialist:
    """Оператор заводит специалиста; телефон нормализуется (ADR-0053)."""
    now = now or utcnow()
    async with uow:
        specialist = Specialist(
            full_name=full_name,
            phone=phone,
            public_bio=public_bio,
            created_at=now,
            updated_at=now,
        )
        await uow.specialists.add(specialist)
        await uow.commit()
    return specialist


async def update_specialist(
    uow: UnitOfWork,
    *,
    specialist_id: UUID,
    full_name: str,
    phone: str,
    public_bio: str | None,
    now: datetime | None = None,
) -> Specialist:
    """Оператор меняет данные специалиста. Слоты ссылаются на специалиста и не меняются."""
    now = now or utcnow()
    async with uow:
        specialist = await uow.specialists.get_for_update(specialist_id)
        if specialist is None:
            raise NotFound(f"Специалист {specialist_id} не найден")
        specialist = replace(
            specialist, full_name=full_name, phone=phone, public_bio=public_bio, updated_at=now
        )
        await uow.specialists.update(specialist)
        await uow.commit()
    return specialist


async def delete_specialist(
    uow: UnitOfWork, *, specialist_id: UUID, tz: tzinfo, now: datetime | None = None
) -> None:
    """Оператор удаляет специалиста, если он не нужен действующим правилам и будущим
    активным слотам; его связи с услугами и залами снимаются (ADR-0053)."""
    now = now or utcnow()
    async with uow:
        specialist = await uow.specialists.get_for_update(specialist_id)
        if specialist is None:
            raise NotFound(f"Специалист {specialist_id} не найден")
        await _ensure_not_in_use(uow, field="specialist_id", item_id=specialist_id, tz=tz, now=now)
        specialist.delete(now)
        await uow.specialists.update(specialist)
        for service_link in await uow.specialist_services.list():
            if service_link.specialist_id == specialist_id:
                service_link.delete(now)
                await uow.specialist_services.update(service_link)
        for room_link in await uow.room_specialists.list():
            if room_link.specialist_id == specialist_id:
                room_link.delete(now)
                await uow.room_specialists.update(room_link)
        await uow.commit()


async def create_service(
    uow: UnitOfWork,
    *,
    name: str,
    price_amount: int,
    description: str | None = None,
    now: datetime | None = None,
) -> Service:
    """Оператор заводит услугу (ADR-0053)."""
    now = now or utcnow()
    async with uow:
        service = Service(
            name=name,
            price_amount=price_amount,
            description=description,
            created_at=now,
            updated_at=now,
        )
        await uow.services.add(service)
        await uow.commit()
    return service


async def update_service(
    uow: UnitOfWork,
    *,
    service_id: UUID,
    name: str,
    price_amount: int,
    description: str | None,
    now: datetime | None = None,
) -> Service:
    """Оператор меняет услугу. Новая цена действует для новых броней: сумма уже
    созданных броней не меняется (ADR-0004, ADR-0033)."""
    now = now or utcnow()
    async with uow:
        service = await uow.services.get_for_update(service_id)
        if service is None:
            raise NotFound(f"Услуга {service_id} не найдена")
        service = replace(
            service, name=name, price_amount=price_amount, description=description, updated_at=now
        )
        await uow.services.update(service)
        await uow.commit()
    return service


async def delete_service(
    uow: UnitOfWork, *, service_id: UUID, tz: tzinfo, now: datetime | None = None
) -> None:
    """Оператор удаляет услугу, если она не нужна действующим правилам и будущим
    активным слотам; её связи со специалистами снимаются (ADR-0053)."""
    now = now or utcnow()
    async with uow:
        service = await uow.services.get_for_update(service_id)
        if service is None:
            raise NotFound(f"Услуга {service_id} не найдена")
        await _ensure_not_in_use(uow, field="service_id", item_id=service_id, tz=tz, now=now)
        service.delete(now)
        await uow.services.update(service)
        for service_link in await uow.specialist_services.list():
            if service_link.service_id == service_id:
                service_link.delete(now)
                await uow.specialist_services.update(service_link)
        await uow.commit()


async def link_specialist_service(
    uow: UnitOfWork, *, specialist_id: UUID, service_id: UUID, now: datetime | None = None
) -> SpecialistService:
    """Оператор отмечает, что специалист оказывает услугу. Повтор возвращает уже
    действующую связь (ADR-0053)."""
    now = now or utcnow()
    async with uow:
        if await uow.specialists.get(specialist_id) is None:
            raise NotFound(f"Специалист {specialist_id} не найден")
        if await uow.services.get(service_id) is None:
            raise NotFound(f"Услуга {service_id} не найдена")
        for existing in await uow.specialist_services.list():
            if existing.specialist_id == specialist_id and existing.service_id == service_id:
                return existing
        link = SpecialistService(
            specialist_id=specialist_id, service_id=service_id, created_at=now, updated_at=now
        )
        await uow.specialist_services.add(link)
        await uow.commit()
    return link


async def unlink_specialist_service(
    uow: UnitOfWork, *, specialist_id: UUID, service_id: UUID, now: datetime | None = None
) -> None:
    """Оператор снимает связь специалиста с услугой. Созданные слоты не меняются,
    генерация пропускает правила без связи (ADR-0031)."""
    now = now or utcnow()
    async with uow:
        for link in await uow.specialist_services.list():
            if link.specialist_id == specialist_id and link.service_id == service_id:
                link.delete(now)
                await uow.specialist_services.update(link)
                await uow.commit()
                return
    raise NotFound(f"Специалист {specialist_id} не связан с услугой {service_id}")


async def link_room_specialist(
    uow: UnitOfWork, *, room_id: UUID, specialist_id: UUID, now: datetime | None = None
) -> RoomSpecialist:
    """Оператор отмечает, что специалист работает в зале. Повтор возвращает уже
    действующую связь (ADR-0053)."""
    now = now or utcnow()
    async with uow:
        if await uow.rooms.get(room_id) is None:
            raise NotFound(f"Зал {room_id} не найден")
        if await uow.specialists.get(specialist_id) is None:
            raise NotFound(f"Специалист {specialist_id} не найден")
        for existing in await uow.room_specialists.list():
            if existing.room_id == room_id and existing.specialist_id == specialist_id:
                return existing
        link = RoomSpecialist(
            room_id=room_id, specialist_id=specialist_id, created_at=now, updated_at=now
        )
        await uow.room_specialists.add(link)
        await uow.commit()
    return link


async def unlink_room_specialist(
    uow: UnitOfWork, *, room_id: UUID, specialist_id: UUID, now: datetime | None = None
) -> None:
    """Оператор снимает связь специалиста с залом. Созданные слоты не меняются,
    генерация пропускает правила без связи (ADR-0031)."""
    now = now or utcnow()
    async with uow:
        for link in await uow.room_specialists.list():
            if link.room_id == room_id and link.specialist_id == specialist_id:
                link.delete(now)
                await uow.room_specialists.update(link)
                await uow.commit()
                return
    raise NotFound(f"Специалист {specialist_id} не связан с залом {room_id}")


async def _ensure_not_in_use(
    uow: UnitOfWork, *, field: str, item_id: UUID, tz: tzinfo, now: datetime
) -> None:
    """Запись справочника нужна, пока на неё ссылаются правила, действующие сегодня или
    позже, или активные слоты, которые ещё не начались (ADR-0053)."""
    today = now.astimezone(tz).date()
    rules = [
        rule
        for rule in await uow.schedule_rules.list_valid_between(date_from=today, date_to=date.max)
        if getattr(rule, field) == item_id
    ]
    if rules:
        raise StillInUse(
            f"{item_id} указан в действующих правилах расписания ({len(rules)}): "
            "сначала завершите их"
        )
    slots = [
        slot
        for slot in await uow.slots.list_starting_between(starts_from=now, starts_before=FAR_FUTURE)
        if getattr(slot, field) == item_id
        and slot.status is SlotStatus.ACTIVE
        and slot.starts_at > now
    ]
    if slots:
        raise StillInUse(
            f"{item_id} указан в будущих активных слотах ({len(slots)}): сначала отмените их"
        )
