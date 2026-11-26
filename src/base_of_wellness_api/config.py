"""Конфигурация из переменных окружения. Модуль `base_of_wellness` её не читает (ADR-0046)."""

from collections.abc import Mapping
from datetime import timedelta
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

MIN_TOKEN_LENGTH = 32
# LiveKit отклоняет секрет короче 32 символов.
MIN_LIVEKIT_SECRET_LENGTH = 32

LIVEKIT_VARIABLES = (
    "BOW_LIVEKIT_URL",
    "BOW_LIVEKIT_API_URL",
    "BOW_LIVEKIT_API_KEY",
    "BOW_LIVEKIT_API_SECRET",
)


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


def livekit(env: Mapping[str, str]) -> dict[str, str] | None:
    """Подключение к LiveKit (ADR-0065): адрес для браузера (`wss://…`), адрес API для
    сервера, ключ и секрет. Не задано ничего — видеозвонки выключены; задано не всё —
    ошибка, чтобы не выкатить наполовину настроенное."""
    values = {name: env.get(name, "").strip() for name in LIVEKIT_VARIABLES}
    if not any(values.values()):
        return None
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise ConfigError(f"Видеозвонки настроены не полностью, нет: {', '.join(missing)}")
    if not values["BOW_LIVEKIT_URL"].startswith("wss://"):
        raise ConfigError("BOW_LIVEKIT_URL: нужен адрес wss://")
    if len(values["BOW_LIVEKIT_API_SECRET"]) < MIN_LIVEKIT_SECRET_LENGTH:
        raise ConfigError(f"BOW_LIVEKIT_API_SECRET: короче {MIN_LIVEKIT_SECRET_LENGTH} символов")
    return values


def call_link_ttl(env: Mapping[str, str]) -> timedelta:
    """Срок ссылки на звонок, по умолчанию 24 часа (ADR-0065)."""
    return timedelta(hours=_positive_int(env, "BOW_CALL_LINK_TTL_HOURS", default=24))


def call_max_duration(env: Mapping[str, str]) -> timedelta:
    """Наибольшая длительность звонка от входа тренера, по умолчанию 2 часа (ADR-0065)."""
    return timedelta(minutes=_positive_int(env, "BOW_CALL_MAX_MINUTES", default=120))


def call_group_size(env: Mapping[str, str]) -> int:
    """Сколько клиентов пускает групповой звонок, тренер сверх них; по умолчанию 10
    (ADR-0067)."""
    return _positive_int(env, "BOW_CALL_GROUP_SIZE", default=10)


def _positive_int(env: Mapping[str, str], name: str, *, default: int) -> int:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    if not raw.isdigit() or int(raw) < 1:
        raise ConfigError(f"{name}: нужно целое число больше нуля")
    return int(raw)


def _required(env: Mapping[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise ConfigError(f"Не задана переменная окружения {name}")
    return value
