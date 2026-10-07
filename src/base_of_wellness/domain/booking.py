from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from base_of_wellness.domain.base import Entity, utcnow
from base_of_wellness.domain.enums import BookingStatus, DiscountType
from base_of_wellness.domain.errors import InvalidTransition, PriceChangeNotAllowed
from base_of_wellness.domain.money import apply_discount, validate_discount, validate_price

OCCUPYING_STATUSES = frozenset({BookingStatus.ACTIVE, BookingStatus.NEEDS_ATTENTION})
PRICE_CHANGE_STATUSES = frozenset({BookingStatus.ACTIVE, BookingStatus.NEEDS_ATTENTION})

_ALLOWED: dict[BookingStatus, frozenset[BookingStatus]] = {
    BookingStatus.ACTIVE: frozenset(
        {
            BookingStatus.NEEDS_ATTENTION,
            BookingStatus.CANCELLED_BY_CLIENT,
            BookingStatus.COMPLETED,
            BookingStatus.NO_SHOW,
        }
    ),
    BookingStatus.NEEDS_ATTENTION: frozenset(
        {
            BookingStatus.CANCELLED_BY_CLIENT,
            BookingStatus.COMPLETED,
            BookingStatus.NO_SHOW,
        }
    ),
    BookingStatus.CANCELLED_BY_CLIENT: frozenset(),
    BookingStatus.COMPLETED: frozenset(),
    BookingStatus.NO_SHOW: frozenset(),
}


@dataclass(kw_only=True)
class Booking(Entity):
    client_id: UUID
    slot_id: UUID
    price_amount: int
    created_by_operator_id: UUID
    discount_type: DiscountType | None = None
    discount_value: int | None = None
    status: BookingStatus = BookingStatus.ACTIVE
    inquiry_id: UUID | None = None
    price_changed_by_operator_id: UUID | None = None
    price_changed_at: datetime | None = None

    def __post_init__(self) -> None:
        validate_price(self.price_amount)
        validate_discount(self.discount_type, self.discount_value)

    @property
    def total_amount(self) -> int:
        return apply_discount(self.price_amount, self.discount_type, self.discount_value)

    @property
    def occupies_slot(self) -> bool:
        return self.status in OCCUPYING_STATUSES

    def is_unmarked(self, *, slot_ends_at: datetime, now: datetime) -> bool:
        """Слот закончился, а явка или неявка не отмечены: бронь всё ещё `active` (ADR-0048).

        Признак вычисляемый, статус брони он не меняет.
        """
        return self.status is BookingStatus.ACTIVE and slot_ends_at <= now

    def change_price(
        self,
        *,
        price_amount: int,
        operator_id: UUID,
        at: datetime | None = None,
    ) -> None:
        """Ручное изменение суммы оператором (ADR-0010, ADR-0037)."""
        if self.status not in PRICE_CHANGE_STATUSES:
            raise PriceChangeNotAllowed(f"Бронь в статусе {self.status}: сумму менять нельзя")
        validate_price(price_amount)
        if price_amount == self.price_amount:
            return
        self.price_amount = price_amount
        self.price_changed_by_operator_id = operator_id
        self.price_changed_at = at or utcnow()
        self.touch(self.price_changed_at)

    def set_discount(
        self,
        *,
        discount_type: DiscountType | None,
        discount_value: int | None,
        at: datetime | None = None,
    ) -> None:
        """Задать, изменить или снять скидку (ADR-0012, ADR-0027, ADR-0038)."""
        if self.status not in PRICE_CHANGE_STATUSES:
            raise PriceChangeNotAllowed(f"Бронь в статусе {self.status}: скидку менять нельзя")
        validate_discount(discount_type, discount_value)
        if (discount_type, discount_value) == (self.discount_type, self.discount_value):
            return
        self.discount_type = discount_type
        self.discount_value = discount_value
        self.touch(at)

    def mark_needs_attention(self, at: datetime | None = None) -> None:
        self._transition_to(BookingStatus.NEEDS_ATTENTION, at)

    def cancel_by_client(self, at: datetime | None = None) -> None:
        self._transition_to(BookingStatus.CANCELLED_BY_CLIENT, at)

    def complete(self, at: datetime | None = None) -> None:
        self._transition_to(BookingStatus.COMPLETED, at)

    def mark_no_show(self, at: datetime | None = None) -> None:
        self._transition_to(BookingStatus.NO_SHOW, at)

    def _transition_to(self, target: BookingStatus, at: datetime | None) -> None:
        if target not in _ALLOWED[self.status]:
            raise InvalidTransition(f"Бронь: переход {self.status} → {target} запрещён")
        self.status = target
        self.touch(at)
