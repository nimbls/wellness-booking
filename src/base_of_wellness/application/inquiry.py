from datetime import datetime, timedelta
from uuid import UUID

from base_of_wellness.application.errors import NotFound
from base_of_wellness.domain import Client, Inquiry, normalize_phone, utcnow
from base_of_wellness.ports import UnitOfWork


async def create_inquiry(
    uow: UnitOfWork,
    *,
    phone: str,
    full_name: str,
    email: str | None = None,
    socials: dict[str, str] | None = None,
    reason_for_visit: str | None = None,
    health_notes: str | None = None,
    specialist_id: UUID | None = None,
    room_id: UUID | None = None,
    service_id: UUID | None = None,
    comment: str | None = None,
    now: datetime | None = None,
) -> Inquiry:
    """Клиент оставляет заявку; клиент ищется по телефону (ADR-0015).

    Найденный клиент не меняется: данные из заявки ему не переносятся (ADR-0036).
    Не найден — создаётся новый клиент с данными из заявки.
    """
    now = now or utcnow()
    phone = normalize_phone(phone)
    async with uow:
        if specialist_id is not None and await uow.specialists.get(specialist_id) is None:
            raise NotFound(f"Специалист {specialist_id} не найден")
        if room_id is not None and await uow.rooms.get(room_id) is None:
            raise NotFound(f"Зал {room_id} не найден")
        if service_id is not None and await uow.services.get(service_id) is None:
            raise NotFound(f"Услуга {service_id} не найдена")
        client = await uow.clients.get_by_phone(phone)
        if client is None:
            client = Client(
                full_name=full_name,
                phone=phone,
                email=email,
                socials=dict(socials or {}),
                reason_for_visit=reason_for_visit,
                health_notes=health_notes,
                created_at=now,
                updated_at=now,
            )
            await uow.clients.add(client)
        inquiry = Inquiry(
            client_id=client.id,
            specialist_id=specialist_id,
            room_id=room_id,
            service_id=service_id,
            comment=comment,
            created_at=now,
            updated_at=now,
        )
        await uow.inquiries.add(inquiry)
        await uow.commit()
    return inquiry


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
