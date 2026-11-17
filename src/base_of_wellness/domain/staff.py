from collections.abc import Iterable
from dataclasses import dataclass
from uuid import UUID

from base_of_wellness.domain.base import Entity
from base_of_wellness.domain.enums import OperatorRole
from base_of_wellness.domain.errors import AssignmentNotAllowed
from base_of_wellness.domain.phone import normalize_phone


@dataclass(kw_only=True)
class Specialist(Entity):
    full_name: str
    phone: str
    public_bio: str | None = None

    def __post_init__(self) -> None:
        self.phone = normalize_phone(self.phone)


@dataclass(kw_only=True)
class Operator(Entity):
    full_name: str
    phone: str | None = None
    is_active: bool = True
    role: OperatorRole = OperatorRole.OPERATOR

    def __post_init__(self) -> None:
        if self.phone is not None:
            self.phone = normalize_phone(self.phone)


@dataclass(kw_only=True)
class SpecialistService(Entity):
    specialist_id: UUID
    service_id: UUID


@dataclass(kw_only=True)
class RoomSpecialist(Entity):
    room_id: UUID
    specialist_id: UUID


def is_assignment_allowed(
    *,
    specialist_id: UUID,
    service_id: UUID,
    room_id: UUID,
    specialist_services: Iterable[SpecialistService],
    room_specialists: Iterable[RoomSpecialist],
) -> bool:
    provides_service = any(
        link.specialist_id == specialist_id and link.service_id == service_id
        for link in specialist_services
        if not link.is_deleted
    )
    works_in_room = any(
        link.room_id == room_id and link.specialist_id == specialist_id
        for link in room_specialists
        if not link.is_deleted
    )
    return provides_service and works_in_room


def ensure_assignment_allowed(
    *,
    specialist_id: UUID,
    service_id: UUID,
    room_id: UUID,
    specialist_services: Iterable[SpecialistService],
    room_specialists: Iterable[RoomSpecialist],
) -> None:
    if not is_assignment_allowed(
        specialist_id=specialist_id,
        service_id=service_id,
        room_id=room_id,
        specialist_services=specialist_services,
        room_specialists=room_specialists,
    ):
        raise AssignmentNotAllowed(
            f"Специалист {specialist_id} не оказывает услугу {service_id} "
            f"или не работает в зале {room_id}"
        )
