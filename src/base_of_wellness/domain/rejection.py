from dataclasses import dataclass
from uuid import UUID

from base_of_wellness.domain.base import Entity
from base_of_wellness.domain.enums import RejectionKind
from base_of_wellness.domain.errors import InvalidRejection


@dataclass(kw_only=True)
class Rejection(Entity):
    kind: RejectionKind
    reason: str
    created_by_operator_id: UUID
    inquiry_id: UUID | None = None
    booking_id: UUID | None = None

    def __post_init__(self) -> None:
        if not self.reason.strip():
            raise InvalidRejection("Причина отказа обязательна")
        if self.kind is RejectionKind.INQUIRY_REJECTED:
            linked_correctly = self.inquiry_id is not None and self.booking_id is None
        else:
            linked_correctly = self.booking_id is not None and self.inquiry_id is None
        if not linked_correctly:
            raise InvalidRejection(f"Отказ {self.kind}: должна быть ровно одна ссылка нужного типа")

    @classmethod
    def for_inquiry(
        cls,
        *,
        inquiry_id: UUID,
        reason: str,
        created_by_operator_id: UUID,
    ) -> "Rejection":
        return cls(
            kind=RejectionKind.INQUIRY_REJECTED,
            inquiry_id=inquiry_id,
            reason=reason,
            created_by_operator_id=created_by_operator_id,
        )

    @classmethod
    def for_no_show(
        cls,
        *,
        booking_id: UUID,
        reason: str,
        created_by_operator_id: UUID,
    ) -> "Rejection":
        return cls(
            kind=RejectionKind.NO_SHOW,
            booking_id=booking_id,
            reason=reason,
            created_by_operator_id=created_by_operator_id,
        )
