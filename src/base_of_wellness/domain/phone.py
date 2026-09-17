import re

from base_of_wellness.domain.errors import InvalidPhone

MIN_DIGITS = 11
MAX_DIGITS = 15
RUSSIAN_LOCAL_PREFIX = "8"
RUSSIAN_COUNTRY_CODE = "7"

_NON_DIGITS = re.compile(r"\D")


def normalize_phone(raw: str) -> str:
    """Приводит телефон к виду +<код страны><номер>. Уникальность клиента опирается на этот вид."""
    digits = _NON_DIGITS.sub("", raw)
    if digits.startswith(RUSSIAN_LOCAL_PREFIX) and len(digits) == MIN_DIGITS:
        digits = RUSSIAN_COUNTRY_CODE + digits[1:]
    if not MIN_DIGITS <= len(digits) <= MAX_DIGITS:
        raise InvalidPhone(f"Телефон должен содержать код страны и {MIN_DIGITS}-{MAX_DIGITS} цифр")
    return f"+{digits}"
