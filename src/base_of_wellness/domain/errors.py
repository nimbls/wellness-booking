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


class ClientAnonymized(DomainError):
    pass
