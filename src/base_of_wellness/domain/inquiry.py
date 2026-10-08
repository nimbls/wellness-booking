from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from base_of_wellness.domain.base import Entity, utcnow
from base_of_wellness.domain.enums import InquiryStatus
from base_of_wellness.domain.errors import InvalidTransition

_ALLOWED: dict[InquiryStatus, frozenset[InquiryStatus]] = {
    InquiryStatus.NEW: frozenset(
        {InquiryStatus.OVERDUE, InquiryStatus.BOOKED, InquiryStatus.REJECTED}
    ),
    InquiryStatus.OVERDUE: frozenset({InquiryStatus.BOOKED, InquiryStatus.REJECTED}),
    InquiryStatus.BOOKED: frozenset(),
    InquiryStatus.REJECTED: frozenset(),
}


@dataclass(kw_only=True)
class Inquiry(Entity):
    client_id: UUID
    specialist_id: UUID | None = None
    room_id: UUID | None = None
    service_id: UUID | None = None
    comment: str | None = None
    status: InquiryStatus = InquiryStatus.NEW
    created_by_operator_id: UUID | None = None

    def is_overdue(self, *, processing_days: int, now: datetime | None = None) -> bool:
        if self.status is not InquiryStatus.NEW:
            return False
        deadline = self.created_at + timedelta(days=processing_days)
        return (now or utcnow()) >= deadline

    def mark_overdue(self, at: datetime | None = None) -> None:
        self._transition_to(InquiryStatus.OVERDUE, at)

    def mark_booked(self, at: datetime | None = None) -> None:
        self._transition_to(InquiryStatus.BOOKED, at)

    def mark_rejected(self, at: datetime | None = None) -> None:
        self._transition_to(InquiryStatus.REJECTED, at)

    def _transition_to(self, target: InquiryStatus, at: datetime | None) -> None:
        if target not in _ALLOWED[self.status]:
            raise InvalidTransition(f"Заявка: переход {self.status} → {target} запрещён")
        self.status = target
        self.touch(at)
