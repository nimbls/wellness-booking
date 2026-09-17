from dataclasses import dataclass

from base_of_wellness.domain.base import Entity
from base_of_wellness.domain.money import validate_price


@dataclass(kw_only=True)
class Hall(Entity):
    name: str
    description: str | None = None


@dataclass(kw_only=True)
class Service(Entity):
    name: str
    price_amount: int
    description: str | None = None

    def __post_init__(self) -> None:
        validate_price(self.price_amount)
