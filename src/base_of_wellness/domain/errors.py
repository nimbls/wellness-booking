class DomainError(Exception):
    pass


class InvalidPhone(DomainError):
    pass


class InvalidDiscount(DomainError):
    pass


class InvalidPrice(DomainError):
    pass


class InvalidTransition(DomainError):
    pass


class PriceChangeNotAllowed(DomainError):
    pass


class SlotNotBookable(DomainError):
    pass


class CapacityExceeded(SlotNotBookable):
    pass


class InvalidRejection(DomainError):
    pass


class InvalidPayment(DomainError):
    pass


class InvalidSchedule(DomainError):
    pass


class AssignmentNotAllowed(DomainError):
    pass


class AlreadyDeleted(DomainError):
    pass


class StillInUse(DomainError):
    """Запись справочника ещё нужна действующим правилам или будущим слотам (ADR-0053)."""


class ClientAnonymized(DomainError):
    pass
