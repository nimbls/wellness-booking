from dataclasses import dataclass, field
from datetime import datetime

from base_of_wellness.domain.base import Entity, utcnow
from base_of_wellness.domain.errors import ClientAnonymized
from base_of_wellness.domain.phone import normalize_phone

ANONYMIZED_FULL_NAME = "Иван Иванов"
ANONYMIZED_PHONE = "+70000000000"


@dataclass(kw_only=True)
class Client(Entity):
    full_name: str
    phone: str
    email: str | None = None
    socials: dict[str, str] = field(default_factory=dict)
    reason_for_visit: str | None = None
    health_notes: str | None = None
    internal_notes: str | None = None
    anonymized_at: datetime | None = None

    def __post_init__(self) -> None:
        if self.is_anonymized:
            return
        self.phone = normalize_phone(self.phone)

    @property
    def is_anonymized(self) -> bool:
        return self.anonymized_at is not None

    def change_phone(self, raw_phone: str, at: datetime | None = None) -> None:
        self._ensure_not_anonymized()
        self.phone = normalize_phone(raw_phone)
        self.touch(at)

    def anonymize(self, at: datetime | None = None) -> None:
        self._ensure_not_anonymized()
        self.anonymized_at = at or utcnow()
        self.full_name = ANONYMIZED_FULL_NAME
        self.phone = ANONYMIZED_PHONE
        self.email = None
        self.socials = {}
        self.reason_for_visit = None
        self.health_notes = None
        self.internal_notes = None
        self.touch(self.anonymized_at)

    def ensure_can_book(self) -> None:
        """Обезличенного клиента не записывают на слоты (ADR-0034)."""
        if self.is_anonymized:
            raise ClientAnonymized(f"Клиент {self.id} обезличен, новые брони запрещены")

    def _ensure_not_anonymized(self) -> None:
        if self.is_anonymized:
            raise ClientAnonymized(f"Клиент {self.id} обезличен, изменения запрещены")
