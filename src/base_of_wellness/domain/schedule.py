from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, tzinfo
from uuid import UUID

from base_of_wellness.domain.base import Entity, utcnow
from base_of_wellness.domain.enums import SlotStatus
from base_of_wellness.domain.errors import (
    CapacityExceeded,
    InvalidSchedule,
    InvalidTransition,
    SlotNotBookable,
)
from base_of_wellness.domain.staff import (
    RoomSpecialist,
    SpecialistService,
    is_assignment_allowed,
)

MONDAY = 0
SUNDAY = 6


@dataclass(kw_only=True)
class ScheduleRule(Entity):
    room_id: UUID
    specialist_id: UUID
    service_id: UUID
    weekday: int
    start_time: time
    end_time: time
    capacity: int
    valid_from: date
    valid_until: date | None = None

    def __post_init__(self) -> None:
        if not MONDAY <= self.weekday <= SUNDAY:
            raise InvalidSchedule("День недели задаётся числом от 0 до 6")
        if self.start_time >= self.end_time:
            raise InvalidSchedule("Начало занятия должно быть раньше окончания")
        if self.capacity < 1:
            raise InvalidSchedule("Вместимость должна быть положительной")
        if self.valid_until is not None and self.valid_until < self.valid_from:
            raise InvalidSchedule("Дата окончания действия раньше даты начала")

    def covers(self, day: date) -> bool:
        if day < self.valid_from:
            return False
        if self.valid_until is not None and day > self.valid_until:
            return False
        return day.weekday() == self.weekday


@dataclass(kw_only=True)
class ScheduleException(Entity):
    date_from: date
    date_to: date
    specialist_id: UUID | None = None
    room_id: UUID | None = None
    reason: str | None = None

    def __post_init__(self) -> None:
        if self.specialist_id is None and self.room_id is None:
            raise InvalidSchedule("Исключение должно указывать специалиста или зал")
        if self.date_to < self.date_from:
            raise InvalidSchedule("Дата окончания исключения раньше даты начала")

    def blocks(self, *, day: date, specialist_id: UUID, room_id: UUID) -> bool:
        if not self.date_from <= day <= self.date_to:
            return False
        if self.specialist_id is not None and self.specialist_id == specialist_id:
            return True
        return self.room_id is not None and self.room_id == room_id


@dataclass(kw_only=True)
class Slot(Entity):
    room_id: UUID
    specialist_id: UUID
    service_id: UUID
    starts_at: datetime
    ends_at: datetime
    capacity: int
    status: SlotStatus = SlotStatus.ACTIVE
    schedule_rule_id: UUID | None = None
    local_date: date | None = None

    def __post_init__(self) -> None:
        if (self.schedule_rule_id is None) != (self.local_date is None):
            raise InvalidSchedule("Дата по расписанию задаётся вместе с правилом")
        if self.starts_at.tzinfo is None or self.ends_at.tzinfo is None:
            raise InvalidSchedule("Время занятия задаётся с часовым поясом")
        if self.starts_at >= self.ends_at:
            raise InvalidSchedule("Начало занятия должно быть раньше окончания")
        if self.capacity < 1:
            raise InvalidSchedule("Вместимость должна быть положительной")

    def cancel(self, at: datetime | None = None) -> None:
        if self.status is SlotStatus.CANCELLED:
            raise InvalidTransition(f"Слот {self.id} уже отменён")
        self.status = SlotStatus.CANCELLED
        self.touch(at)

    def change_capacity(self, capacity: int, *, occupied: int, at: datetime | None = None) -> None:
        """Вместимость не меньше одного и не меньше броней, занимающих места (ADR-0053)."""
        if capacity < 1:
            raise InvalidSchedule("Вместимость должна быть положительной")
        if capacity < occupied:
            raise CapacityExceeded(
                f"На слот {self.id} записано {occupied}, мест не может быть меньше"
            )
        self.capacity = capacity
        self.touch(at)

    def ensure_can_book(
        self,
        *,
        occupied: int,
        by_client: bool,
        now: datetime | None = None,
    ) -> None:
        if self.status is not SlotStatus.ACTIVE:
            raise SlotNotBookable(f"Слот {self.id} отменён")
        if by_client and self.starts_at <= (now or utcnow()):
            raise SlotNotBookable("Клиент может записаться только на будущее занятие")
        if occupied >= self.capacity:
            raise CapacityExceeded(f"Слот {self.id} заполнен: мест {self.capacity}")


def generate_slots(
    *,
    rules: Iterable[ScheduleRule],
    exceptions: Iterable[ScheduleException],
    existing: Iterable[Slot],
    specialist_services: Iterable[SpecialistService],
    room_specialists: Iterable[RoomSpecialist],
    date_from: date,
    date_to: date,
    tz: tzinfo,
) -> list[Slot]:
    if date_to < date_from:
        raise InvalidSchedule("Дата окончания периода раньше даты начала")
    specialist_services = list(specialist_services)
    room_specialists = list(room_specialists)
    active_rules = [
        rule
        for rule in rules
        if not rule.is_deleted
        and is_assignment_allowed(
            specialist_id=rule.specialist_id,
            service_id=rule.service_id,
            room_id=rule.room_id,
            specialist_services=specialist_services,
            room_specialists=room_specialists,
        )
    ]
    active_exceptions = [exc for exc in exceptions if not exc.is_deleted]
    generated = {
        (slot.schedule_rule_id, slot.local_date)
        for slot in existing
        if slot.schedule_rule_id is not None
    }
    slots: list[Slot] = []
    day = date_from
    while day <= date_to:
        for rule in active_rules:
            if not rule.covers(day) or (rule.id, day) in generated:
                continue
            if any(
                exc.blocks(day=day, specialist_id=rule.specialist_id, room_id=rule.room_id)
                for exc in active_exceptions
            ):
                continue
            slots.append(
                Slot(
                    room_id=rule.room_id,
                    specialist_id=rule.specialist_id,
                    service_id=rule.service_id,
                    starts_at=datetime.combine(day, rule.start_time, tzinfo=tz),
                    ends_at=datetime.combine(day, rule.end_time, tzinfo=tz),
                    capacity=rule.capacity,
                    schedule_rule_id=rule.id,
                    local_date=day,
                )
            )
        day += timedelta(days=1)
    return slots
