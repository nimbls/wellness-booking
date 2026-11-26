"""Ссылка на видеозвонок (ADR-0065): служебная запись транспорта, как токены операторов
(ADR-0063). Общая для адаптеров БД и памяти."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID


class CallKind(StrEnum):
    INDIVIDUAL = "individual"  # тренер и один клиент (ADR-0065)
    GROUP = "group"  # тренер и несколько клиентов, клиенты видят только тренера (ADR-0067)


@dataclass(frozen=True)
class CallLink:
    id: UUID
    created_by_operator_id: UUID
    kind: CallKind
    room: str
    created_at: datetime
    expires_at: datetime
    started_at: datetime | None = None
    ended_at: datetime | None = None

    def deadline(self, max_duration: timedelta) -> datetime:
        """До какого момента по ссылке можно войти. До первого входа тренера — срок
        ссылки, после — конец звонка: истечение ссылки идущий звонок не рвёт."""
        if self.started_at is None:
            return self.expires_at
        return self.started_at + max_duration

    def is_open(self, at: datetime, max_duration: timedelta) -> bool:
        return self.ended_at is None and at < self.deadline(max_duration)
