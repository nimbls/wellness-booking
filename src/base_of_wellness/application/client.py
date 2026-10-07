from datetime import datetime
from uuid import UUID

from base_of_wellness.application.errors import NotFound
from base_of_wellness.domain import Client, normalize_phone, utcnow
from base_of_wellness.ports import UnitOfWork


async def anonymize_client(
    uow: UnitOfWork,
    *,
    client_id: UUID,
    now: datetime | None = None,
) -> Client:
    """Персональные данные клиента затираются заглушками, проставляется `anonymized_at`.

    Брони, посещения, отказы и платежи остаются. Необратимо: повторное обезличивание
    отклоняется ошибкой `ClientAnonymized` (ADR-0016, ADR-0026, ADR-0028).
    """
    now = now or utcnow()
    async with uow:
        client = await uow.clients.get_for_update(client_id)
        if client is None:
            raise NotFound(f"Клиент {client_id} не найден")
        client.anonymize(now)
        await uow.clients.update(client)
        await uow.commit()
    return client


async def find_client_by_phone(uow: UnitOfWork, *, phone: str) -> Client:
    """Оператор ищет клиента по телефону в любом написании. Обезличенные не находятся
    (ADR-0015, ADR-0016)."""
    phone = normalize_phone(phone)
    async with uow:
        client = await uow.clients.get_by_phone(phone)
    if client is None:
        raise NotFound(f"Клиент с телефоном {phone} не найден")
    return client
