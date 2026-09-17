from dataclasses import dataclass
from uuid import UUID

from base_of_wellness.domain.base import Entity


@dataclass(kw_only=True)
class Visit(Entity):
    booking_id: UUID
    marked_by_operator_id: UUID
