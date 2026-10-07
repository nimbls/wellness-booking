from datetime import datetime, timedelta

from base_of_wellness.domain import Inquiry, utcnow
from base_of_wellness.ports import UnitOfWork


async def mark_overdue_inquiries(
    uow: UnitOfWork,
    *,
    processing_days: int,
    now: datetime | None = None,
) -> list[Inquiry]:
    """Система переводит в `overdue` заявки `new`, срок обработки которых истёк.

    Команда для внешнего планировщика, идемпотентна: повторный запуск ничего не меняет.
    Срок обработки в днях передаёт точка сборки из конфигурации (ADR-0008, ADR-0023).
    """
    now = now or utcnow()
    created_before = now - timedelta(days=processing_days)
    marked: list[Inquiry] = []
    async with uow:
        for inquiry in await uow.inquiries.list_new_for_update(created_before=created_before):
            if inquiry.is_overdue(processing_days=processing_days, now=now):
                inquiry.mark_overdue(now)
                await uow.inquiries.update(inquiry)
                marked.append(inquiry)
        await uow.commit()
    return marked
