"""Конфигурация из переменных окружения. Модуль `base_of_wellness` её не читает (ADR-0046)."""

from collections.abc import Mapping
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

MIN_TOKEN_LENGTH = 32


class ConfigError(Exception):
    pass


def database_url(env: Mapping[str, str]) -> str:
    return _required(env, "BOW_DATABASE_URL")


def timezone(env: Mapping[str, str]) -> ZoneInfo:
    """Часовой пояс центра (ADR-0029), например `Europe/Moscow`."""
    name = _required(env, "BOW_TIMEZONE")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ConfigError(f"BOW_TIMEZONE: неизвестный часовой пояс {name!r}") from error


def inquiry_processing_days(env: Mapping[str, str]) -> int:
    """Срок обработки заявки в днях (ADR-0008)."""
    raw = _required(env, "BOW_INQUIRY_PROCESSING_DAYS")
    if not raw.isdigit() or int(raw) < 1:
        raise ConfigError("BOW_INQUIRY_PROCESSING_DAYS: нужно целое число дней больше нуля")
    return int(raw)


def operator_tokens(env: Mapping[str, str]) -> dict[str, UUID]:
    """Прежние токены операторов: `<токен>:<operator_id>` через запятую (ADR-0046). Читает
    только `import-operator-tokens` — перенос в БД; API токены берёт из БД (ADR-0063)."""
    tokens: dict[str, UUID] = {}
    for number, pair in enumerate(_required(env, "BOW_OPERATOR_TOKENS").split(","), start=1):
        token, sep, raw_id = pair.strip().partition(":")
        if not sep:
            raise ConfigError(f"BOW_OPERATOR_TOKENS: запись {number} без ':'")
        if len(token) < MIN_TOKEN_LENGTH:
            raise ConfigError(
                f"BOW_OPERATOR_TOKENS: токен записи {number} короче {MIN_TOKEN_LENGTH} символов"
            )
        if token in tokens:
            raise ConfigError(f"BOW_OPERATOR_TOKENS: токен записи {number} повторяется")
        try:
            tokens[token] = UUID(raw_id)
        except ValueError as error:
            raise ConfigError(
                f"BOW_OPERATOR_TOKENS: в записи {number} operator_id не UUID"
            ) from error
    return tokens


def _required(env: Mapping[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise ConfigError(f"Не задана переменная окружения {name}")
    return value
