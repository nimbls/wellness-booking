from base_of_wellness.application.booking import book_slot
from base_of_wellness.application.errors import ApplicationError, NotFound
from base_of_wellness.application.visit import mark_visit

__all__ = ["ApplicationError", "NotFound", "book_slot", "mark_visit"]
