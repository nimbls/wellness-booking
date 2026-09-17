from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID, uuid4

from base_of_wellness.domain.errors import AlreadyDeleted


def new_id() -> UUID:
    return uuid4()


def utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass(kw_only=True)
class Entity:
    id: UUID = field(default_factory=new_id)
    created_at: datetime = field(default_factory=utcnow)
    updated_at: datetime = field(default_factory=utcnow)
    deleted_at: datetime | None = None

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def touch(self, at: datetime | None = None) -> None:
        self.updated_at = at or utcnow()

    def delete(self, at: datetime | None = None) -> None:
        if self.is_deleted:
            raise AlreadyDeleted(f"{type(self).__name__} {self.id} уже удалён")
        self.deleted_at = at or utcnow()
        self.touch(self.deleted_at)
