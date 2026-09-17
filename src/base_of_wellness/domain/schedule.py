from dataclasses import dataclass
from datetime import date, datetime, time
from uuid import UUID

from base_of_wellness.domain.base import Entity, utcnow
from base_of_wellness.domain.enums import SlotStatus
from base_of_wellness.domain.errors import (
    CapacityExceeded,
    InvalidSchedule,
    InvalidTransition,
    SlotNotBookable,
)

MONDAY = 0
SUNDAY = 6


@dataclass(kw_only=True)
class ScheduleRule(Entity):
    hall_id: UUID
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
    hall_id: UUID | None = None
    reason: str | None = None

    def __post_init__(self) -> None:
        if self.specialist_id is None and self.hall_id is None:
            raise InvalidSchedule("Исключение должно указывать специалиста или зал")
        if self.date_to < self.date_from:
            raise InvalidSchedule("Дата окончания исключения раньше даты начала")

    def blocks(self, *, day: date, specialist_id: UUID, hall_id: UUID) -> bool:
        if not self.date_from <= day <= self.date_to:
            return False
        if self.specialist_id is not None and self.specialist_id == specialist_id:
            return True
        return self.hall_id is not None and self.hall_id == hall_id


@dataclass(kw_only=True)
class Slot(Entity):
    hall_id: UUID
    specialist_id: UUID
    service_id: UUID
    starts_at: datetime
    ends_at: datetime
    capacity: int
    status: SlotStatus = SlotStatus.ACTIVE
    schedule_rule_id: UUID | None = None

    def __post_init__(self) -> None:
        if self.starts_at >= self.ends_at:
            raise InvalidSchedule("Начало занятия должно быть раньше окончания")
        if self.capacity < 1:
            raise InvalidSchedule("Вместимость должна быть положительной")

    def cancel(self, at: datetime | None = None) -> None:
        if self.status is SlotStatus.CANCELLED:
            raise InvalidTransition(f"Слот {self.id} уже отменён")
        self.status = SlotStatus.CANCELLED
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
