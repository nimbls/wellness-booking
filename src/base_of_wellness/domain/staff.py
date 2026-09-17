from dataclasses import dataclass

from base_of_wellness.domain.base import Entity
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

    def __post_init__(self) -> None:
        if self.phone is not None:
            self.phone = normalize_phone(self.phone)
