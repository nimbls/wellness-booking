class ApplicationError(Exception):
    pass


class NotFound(ApplicationError):
    pass


class Conflict(ApplicationError):
    """Параллельная транзакция успела записать то же самое; сценарий можно повторить (ADR-0043)."""
