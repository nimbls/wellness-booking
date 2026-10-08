from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from base_of_wellness.application.errors import NotFound
from base_of_wellness.domain import (
    Client,
    Inquiry,
    InquiryStatus,
    Operator,
    normalize_phone,
    utcnow,
)
from base_of_wellness.ports import UnitOfWork


@dataclass(frozen=True, kw_only=True)
class InquiryEntry:
    """Заявка, её клиент и оператор, который её внёс. Клиента нет, если он удалён
    (ADR-0016); оператора — если клиент оставил заявку сам (ADR-0058, ADR-0059)."""

    inquiry: Inquiry
    client: Client | None
    operator: Operator | None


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
    operator_id: UUID | None = None,
    now: datetime | None = None,
) -> Inquiry:
    """Клиент оставляет заявку; клиент ищется по телефону (ADR-0015).

    Заявку, принятую по телефону, вносит оператор `operator_id` — он её автор; без
    оператора клиент оставил заявку сам (ADR-0058).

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
            created_by_operator_id=operator_id,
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


async def list_inquiries(
    uow: UnitOfWork,
    *,
    statuses: Collection[InquiryStatus],
    created_from: datetime | None = None,
    created_before: datetime | None = None,
) -> list[InquiryEntry]:
    """Оператор разбирает заявки в статусах `statuses`, созданные в `[created_from,
    created_before)`, сначала самые старые (ADR-0048, ADR-0056). Ничего не меняет."""
    async with uow:
        inquiries = await uow.inquiries.list_by_statuses(
            statuses, created_from=created_from, created_before=created_before
        )
        clients = {
            client.id: client
            for client in await uow.clients.list_by_ids({i.client_id for i in inquiries})
        }
        operators = {
            operator.id: operator
            for operator in await uow.operators.list_by_ids(
                {i.created_by_operator_id for i in inquiries if i.created_by_operator_id}
            )
        }
    return [
        InquiryEntry(
            inquiry=inquiry,
            client=clients.get(inquiry.client_id),
            operator=operators.get(inquiry.created_by_operator_id)
            if inquiry.created_by_operator_id is not None
            else None,
        )
        for inquiry in sorted(inquiries, key=lambda inquiry: (inquiry.created_at, inquiry.id))
    ]
