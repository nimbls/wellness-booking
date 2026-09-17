from decimal import ROUND_HALF_UP, Decimal

from base_of_wellness.domain.enums import DiscountType
from base_of_wellness.domain.errors import InvalidDiscount, InvalidPrice

MAX_PERCENT = 100


def validate_price(amount: int) -> None:
    if amount < 0:
        raise InvalidPrice("Сумма не может быть отрицательной")


def validate_discount(discount_type: DiscountType | None, discount_value: int | None) -> None:
    if (discount_type is None) != (discount_value is None):
        raise InvalidDiscount("Тип и значение скидки задаются вместе")
    if discount_type is None or discount_value is None:
        return
    if discount_value <= 0:
        raise InvalidDiscount("Скидка должна быть положительной")
    if discount_type is DiscountType.PERCENT and discount_value > MAX_PERCENT:
        raise InvalidDiscount("Процент скидки не может превышать 100")


def apply_discount(
    price_amount: int,
    discount_type: DiscountType | None = None,
    discount_value: int | None = None,
) -> int:
    validate_price(price_amount)
    validate_discount(discount_type, discount_value)
    if discount_type is None or discount_value is None:
        return price_amount
    if discount_type is DiscountType.AMOUNT:
        return max(price_amount - discount_value, 0)
    discount = Decimal(price_amount) * Decimal(discount_value) / Decimal(MAX_PERCENT)
    return max(price_amount - int(discount.quantize(Decimal(1), rounding=ROUND_HALF_UP)), 0)
