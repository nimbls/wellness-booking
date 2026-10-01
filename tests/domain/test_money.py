import pytest

from base_of_wellness.domain import DiscountType, InvalidDiscount, InvalidPrice, apply_discount


def test_without_discount_total_equals_price() -> None:
    assert apply_discount(150_00) == 150_00


def test_amount_discount_subtracts_kopecks() -> None:
    assert apply_discount(150_00, DiscountType.AMOUNT, 25_50) == 124_50


def test_amount_discount_cannot_make_total_negative() -> None:
    assert apply_discount(100_00, DiscountType.AMOUNT, 150_00) == 0


def test_percent_discount_rounds_half_up() -> None:
    assert apply_discount(1_01, DiscountType.PERCENT, 50) == 50


def test_percent_discount_full() -> None:
    assert apply_discount(150_00, DiscountType.PERCENT, 100) == 0


def test_discount_type_without_value_is_rejected() -> None:
    with pytest.raises(InvalidDiscount):
        apply_discount(150_00, DiscountType.AMOUNT, None)


def test_percent_above_hundred_is_rejected() -> None:
    with pytest.raises(InvalidDiscount):
        apply_discount(150_00, DiscountType.PERCENT, 101)


@pytest.mark.parametrize("discount_type", [DiscountType.AMOUNT, DiscountType.PERCENT])
@pytest.mark.parametrize("value", [0, -1])
def test_non_positive_discount_is_rejected(discount_type: DiscountType, value: int) -> None:
    with pytest.raises(InvalidDiscount):
        apply_discount(150_00, discount_type, value)


def test_zero_price_is_allowed() -> None:
    assert apply_discount(0) == 0


def test_negative_price_is_rejected() -> None:
    with pytest.raises(InvalidPrice):
        apply_discount(-1)
