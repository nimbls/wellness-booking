"""HTTP API для операторов над сценариями `base_of_wellness.application` (ADR-0044, ADR-0046)."""

import asyncio
import os
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from datetime import date, datetime, time, timedelta, tzinfo
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, Query, Request, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from base_of_wellness import application
from base_of_wellness.adapters.call_links import CallKind, CallLink
from base_of_wellness.adapters.db import (
    SqlAccessLog,
    SqlCallLinks,
    SqlOperatorAccess,
    SqlUnitOfWork,
)
from base_of_wellness.application import Conflict, NotFound
from base_of_wellness.domain import DomainError, InquiryStatus, OperatorRole, utcnow
from base_of_wellness.domain import Operator as OperatorEntity
from base_of_wellness.ports import UnitOfWork
from base_of_wellness_api import config
from base_of_wellness_api.access_log import (
    AccessLog,
    access_log_middleware,
    remember_operator,
)
from base_of_wellness_api.calls import (
    CLIENT,
    CLIENT_NAME,
    GROUP_CLIENT_PREFIX,
    LIST_LIMIT,
    TRAINER,
    TRAINER_NAME,
    Calls,
    CallSettings,
    LiveKitRooms,
    end_overdue_calls,
    group_client_identity,
    new_link,
    status_of,
)
from base_of_wellness_api.operator_access import OperatorAccess, digest, new_secret
from base_of_wellness_api.schemas import (
    AlertsOut,
    BookingDetailsOut,
    BookingIn,
    BookingOut,
    CallEntryIn,
    CallEntryOut,
    CallLinkCreatedOut,
    CallLinkIn,
    CallLinkOut,
    CapacityIn,
    CatalogOut,
    ClientBookingOut,
    ClientBriefOut,
    ClientIn,
    ClientOut,
    DiscountIn,
    ErrorOut,
    InquiryEntryOut,
    InquiryIn,
    InquiryOut,
    InvitationAcceptanceIn,
    InvitationAcceptanceOut,
    MeOut,
    PaymentIn,
    PaymentOut,
    PriceIn,
    ReasonIn,
    RejectionOut,
    RoomIn,
    RoomOut,
    RoomSpecialistOut,
    ScheduleExceptionChangeOut,
    ScheduleExceptionIn,
    ScheduleExceptionOut,
    ScheduleRuleChangeOut,
    ScheduleRuleEndIn,
    ScheduleRuleIn,
    ScheduleRuleOut,
    ScheduleRuleReplacementIn,
    ServiceIn,
    ServiceOut,
    SlotBookingOut,
    SlotDetailsOut,
    SlotIn,
    SlotOut,
    SlotSummaryOut,
    SpecialistIn,
    SpecialistOut,
    SpecialistServiceOut,
    VisitOut,
)

PREFIX = "/api/v1"

type Lifespan = Callable[[FastAPI], AbstractAsyncContextManager[None]]
type ExceptionHandler = Callable[[Request, Exception], Awaitable[JSONResponse]]


class InvalidPeriod(DomainError):
    pass


class Unauthorized(Exception):
    """Нет действующего токена оператора или приглашения (ADR-0063)."""


class Forbidden(Exception):
    """Действие только для владельца (ADR-0064)."""


class CallClosed(DomainError):
    """Звонок завершён или ссылка истекла — войти нельзя (ADR-0065)."""


class CallGroupFull(Conflict):
    """В групповом звонке уже наибольшее число клиентов (ADR-0067)."""


class CallNameRequired(DomainError):
    """В групповой звонок входят с именем и ключом устройства (ADR-0067)."""


class CallsDisabled(Exception):
    """LiveKit не настроен — видеозвонки выключены (ADR-0065)."""


def create_app(
    *,
    uow_factory: Callable[[], UnitOfWork],
    operator_access: OperatorAccess,
    tz: tzinfo,
    access_log: AccessLog,
    calls: Calls | None = None,
    docs: bool = False,
    lifespan: Lifespan | None = None,
) -> FastAPI:
    """Собирает приложение. `uow_factory` вызывается на каждый запрос: единица работы
    не делится между запросами (ADR-0042). Описание API (`/docs`, `/openapi.json`)
    открыто только с `docs` — в работе схему API посторонним не показываем (ADR-0051)."""
    bearer = HTTPBearer(auto_error=False)

    async def current_operator(
        request: Request,
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> UUID:
        if credentials is None:
            raise Unauthorized("Нужен действующий токен оператора")
        # Ищется хэш токена (ADR-0063): сам токен в БД не хранится и не сравнивается.
        found = await operator_access.operator_for_token(digest(credentials.credentials))
        if found is None:
            raise Unauthorized("Нужен действующий токен оператора")
        remember_operator(request, found)
        return found

    Operator = Annotated[UUID, Depends(current_operator)]
    Uow = Annotated[UnitOfWork, Depends(uow_factory)]

    async def current_owner(operator_id: Operator) -> UUID:
        operator = await operator_access.get_operator(operator_id)
        if operator is None or operator.role != OperatorRole.OWNER:
            raise Forbidden("Только для владельца")
        return operator_id

    def enabled_calls() -> Calls:
        if calls is None:
            raise CallsDisabled("Видеосвязь не настроена")
        return calls

    Owner = Annotated[UUID, Depends(current_owner)]
    EnabledCalls = Annotated[Calls, Depends(enabled_calls)]

    def call_out(link: CallLink, settings: CallSettings) -> CallLinkOut:
        now = utcnow()
        return CallLinkOut(
            id=link.id,
            kind=link.kind,
            status=status_of(link, at=now, max_duration=settings.max_duration),
            created_at=link.created_at,
            expires_at=link.expires_at,
            started_at=link.started_at,
            ended_at=link.ended_at,
            ends_at=link.deadline(settings.max_duration),
        )

    router = APIRouter(prefix=PREFIX, dependencies=[Depends(current_operator)])

    @router.get("/me")
    async def get_me(operator_id: Operator) -> MeOut:
        operator = await operator_access.get_operator(operator_id)
        if operator is None:
            raise Unauthorized("Нужен действующий токен оператора")
        return MeOut(operator_id=operator.id, full_name=operator.full_name, role=operator.role)

    @router.get("/calls")
    async def list_calls(operator_id: Owner, enabled: EnabledCalls) -> list[CallLinkOut]:
        """Ссылки на видеозвонки, созданные владельцем, сначала новые (ADR-0065)."""
        links = await enabled.links.list_created_by(operator_id, limit=LIST_LIMIT)
        return [call_out(link, enabled.settings) for link in links]

    @router.post("/calls", status_code=status.HTTP_201_CREATED)
    async def create_call(
        operator_id: Owner, enabled: EnabledCalls, body: CallLinkIn | None = None
    ) -> CallLinkCreatedOut:
        """Новая ссылка; код для адреса — только в этом ответе (ADR-0065). Без тела —
        индивидуальный звонок."""
        kind = CallKind.INDIVIDUAL if body is None else body.kind
        link = new_link(operator_id=operator_id, kind=kind, ttl=enabled.settings.link_ttl)
        code = new_secret()
        await enabled.links.create(link, code_hash=digest(code))
        return CallLinkCreatedOut(link=call_out(link, enabled.settings), code=code)

    @router.post("/calls/{call_id}/entry")
    async def enter_call_as_trainer(
        call_id: UUID, operator_id: Owner, enabled: EnabledCalls
    ) -> CallEntryOut:
        """Вход владельца; первый вход начинает отсчёт времени звонка (ADR-0065)."""
        link = await enabled.links.enter_as_creator(
            call_id, operator_id, at=utcnow(), max_duration=enabled.settings.max_duration
        )
        if link is None:
            raise NotFound("Ссылка не найдена")
        if not link.is_open(utcnow(), enabled.settings.max_duration):
            raise CallClosed("Звонок завершён или ссылка истекла")
        return _entry(enabled, link, TRAINER, TRAINER_NAME)

    @router.delete(
        "/calls/{call_id}/participants/{identity}", status_code=status.HTTP_204_NO_CONTENT
    )
    async def remove_call_participant(
        call_id: UUID, identity: str, operator_id: Owner, enabled: EnabledCalls
    ) -> None:
        """Отключает клиента группового звонка (ADR-0067). Войти снова по ссылке он
        может: чтобы не пустить совсем, звонок завершают и создают новую ссылку."""
        link = await enabled.links.get_created_by(call_id, operator_id)
        if link is None or not identity.startswith(GROUP_CLIENT_PREFIX):
            raise NotFound("Участник не найден")
        await enabled.rooms.remove(link.room, identity)

    @router.post("/calls/{call_id}/end")
    async def end_call(call_id: UUID, operator_id: Owner, enabled: EnabledCalls) -> CallLinkOut:
        """Завершает звонок: ссылка перестаёт действовать, участники отключаются."""
        link = await enabled.links.end(call_id, operator_id, at=utcnow())
        if link is None:
            raise NotFound("Ссылка не найдена")
        await enabled.rooms.close(link.room)
        return call_out(link, enabled.settings)

    @router.post("/inquiries", status_code=status.HTTP_201_CREATED)
    async def create_inquiry(body: InquiryIn, uow: Uow, operator_id: Operator) -> InquiryOut:
        inquiry = await application.create_inquiry(
            uow, operator_id=operator_id, **body.model_dump()
        )
        return InquiryOut.model_validate(inquiry)

    @router.post("/inquiries/{inquiry_id}/rejection", status_code=status.HTTP_201_CREATED)
    async def reject_inquiry(
        inquiry_id: UUID, body: ReasonIn, uow: Uow, operator_id: Operator
    ) -> RejectionOut:
        rejection = await application.reject_inquiry(
            uow, operator_id=operator_id, inquiry_id=inquiry_id, reason=body.reason
        )
        return RejectionOut.model_validate(rejection)

    @router.get("/inquiries")
    async def list_inquiries(
        uow: Uow,
        status: Annotated[list[InquiryStatus] | None, Query()] = None,
        date_from: Annotated[date | None, Query()] = None,
        date_to: Annotated[date | None, Query()] = None,
    ) -> list[InquiryEntryOut]:
        """Заявки в статусах `status` (можно повторять), по умолчанию `new` и `overdue`,
        созданные в местные даты центра с `date_from` по `date_to` включительно; без даты —
        без границы с этой стороны (ADR-0056)."""
        if date_from is not None and date_to is not None and date_to < date_from:
            raise InvalidPeriod("date_to раньше date_from")
        entries = await application.list_inquiries(
            uow,
            statuses=set(status or (InquiryStatus.NEW, InquiryStatus.OVERDUE)),
            created_from=None if date_from is None else datetime.combine(date_from, time(), tz),
            created_before=(
                None
                if date_to is None
                else datetime.combine(date_to + timedelta(days=1), time(), tz)
            ),
        )
        return [
            InquiryEntryOut.model_validate(
                _with(
                    InquiryOut.model_validate(entry.inquiry),
                    client=entry.client,
                    created_by_operator=entry.operator,
                )
            )
            for entry in entries
        ]

    @router.get("/catalog")
    async def get_catalog(uow: Uow, with_deleted: Annotated[bool, Query()] = False) -> CatalogOut:
        """С `with_deleted` — и удалённые залы, специалисты и услуги: на них ссылаются
        прошлые слоты (ADR-0053)."""
        catalog = await application.get_catalog(uow, with_deleted=with_deleted)
        return CatalogOut.model_validate({**vars(catalog), "timezone": str(tz)})

    @router.post("/rooms", status_code=status.HTTP_201_CREATED)
    async def create_room(body: RoomIn, uow: Uow) -> RoomOut:
        return RoomOut.model_validate(await application.create_room(uow, **body.model_dump()))

    @router.put("/rooms/{room_id}")
    async def update_room(room_id: UUID, body: RoomIn, uow: Uow) -> RoomOut:
        room = await application.update_room(uow, room_id=room_id, **body.model_dump())
        return RoomOut.model_validate(room)

    @router.delete("/rooms/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def delete_room(room_id: UUID, uow: Uow) -> None:
        await application.delete_room(uow, room_id=room_id, tz=tz)

    @router.put("/rooms/{room_id}/specialists/{specialist_id}")
    async def link_room_specialist(
        room_id: UUID, specialist_id: UUID, uow: Uow
    ) -> RoomSpecialistOut:
        link = await application.link_room_specialist(
            uow, room_id=room_id, specialist_id=specialist_id
        )
        return RoomSpecialistOut.model_validate(link)

    @router.delete(
        "/rooms/{room_id}/specialists/{specialist_id}", status_code=status.HTTP_204_NO_CONTENT
    )
    async def unlink_room_specialist(room_id: UUID, specialist_id: UUID, uow: Uow) -> None:
        await application.unlink_room_specialist(uow, room_id=room_id, specialist_id=specialist_id)

    @router.post("/specialists", status_code=status.HTTP_201_CREATED)
    async def create_specialist(body: SpecialistIn, uow: Uow) -> SpecialistOut:
        specialist = await application.create_specialist(uow, **body.model_dump())
        return SpecialistOut.model_validate(specialist)

    @router.put("/specialists/{specialist_id}")
    async def update_specialist(specialist_id: UUID, body: SpecialistIn, uow: Uow) -> SpecialistOut:
        specialist = await application.update_specialist(
            uow, specialist_id=specialist_id, **body.model_dump()
        )
        return SpecialistOut.model_validate(specialist)

    @router.delete("/specialists/{specialist_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def delete_specialist(specialist_id: UUID, uow: Uow) -> None:
        await application.delete_specialist(uow, specialist_id=specialist_id, tz=tz)

    @router.put("/specialists/{specialist_id}/services/{service_id}")
    async def link_specialist_service(
        specialist_id: UUID, service_id: UUID, uow: Uow
    ) -> SpecialistServiceOut:
        link = await application.link_specialist_service(
            uow, specialist_id=specialist_id, service_id=service_id
        )
        return SpecialistServiceOut.model_validate(link)

    @router.delete(
        "/specialists/{specialist_id}/services/{service_id}",
        status_code=status.HTTP_204_NO_CONTENT,
    )
    async def unlink_specialist_service(specialist_id: UUID, service_id: UUID, uow: Uow) -> None:
        await application.unlink_specialist_service(
            uow, specialist_id=specialist_id, service_id=service_id
        )

    @router.post("/services", status_code=status.HTTP_201_CREATED)
    async def create_service(body: ServiceIn, uow: Uow) -> ServiceOut:
        service = await application.create_service(uow, **body.model_dump())
        return ServiceOut.model_validate(service)

    @router.put("/services/{service_id}")
    async def update_service(service_id: UUID, body: ServiceIn, uow: Uow) -> ServiceOut:
        service = await application.update_service(uow, service_id=service_id, **body.model_dump())
        return ServiceOut.model_validate(service)

    @router.delete("/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def delete_service(service_id: UUID, uow: Uow) -> None:
        await application.delete_service(uow, service_id=service_id, tz=tz)

    @router.get("/schedule-rules")
    async def list_schedule_rules(uow: Uow) -> list[ScheduleRuleOut]:
        """Правила расписания, в том числе завершённые, по дню недели и времени."""
        rules = await application.list_schedule_rules(uow)
        return [ScheduleRuleOut.model_validate(rule) for rule in rules]

    @router.post("/schedule-rules", status_code=status.HTTP_201_CREATED)
    async def create_schedule_rule(body: ScheduleRuleIn, uow: Uow) -> ScheduleRuleChangeOut:
        change = await application.create_schedule_rule(uow, **body.model_dump(), tz=tz)
        return _rule_change_out(change)

    @router.post("/schedule-rules/{rule_id}/replacement")
    async def replace_schedule_rule(
        rule_id: UUID, body: ScheduleRuleReplacementIn, uow: Uow
    ) -> ScheduleRuleChangeOut:
        change = await application.replace_schedule_rule(
            uow, rule_id=rule_id, **body.model_dump(), tz=tz
        )
        return _rule_change_out(change)

    @router.post("/schedule-rules/{rule_id}/end")
    async def end_schedule_rule(
        rule_id: UUID, body: ScheduleRuleEndIn, uow: Uow
    ) -> ScheduleRuleChangeOut:
        change = await application.end_schedule_rule(
            uow, rule_id=rule_id, date_from=body.date_from, tz=tz
        )
        return _rule_change_out(change)

    @router.get("/schedule-exceptions")
    async def list_schedule_exceptions(uow: Uow) -> list[ScheduleExceptionOut]:
        exceptions = await application.list_schedule_exceptions(uow)
        return [ScheduleExceptionOut.model_validate(exc) for exc in exceptions]

    @router.post("/schedule-exceptions", status_code=status.HTTP_201_CREATED)
    async def create_schedule_exception(
        body: ScheduleExceptionIn, uow: Uow
    ) -> ScheduleExceptionChangeOut:
        change = await application.create_schedule_exception(uow, **body.model_dump(), tz=tz)
        return ScheduleExceptionChangeOut(
            exception=ScheduleExceptionOut.model_validate(change.exception),
            affected_slots=[_summary_out(summary) for summary in change.affected],
        )

    @router.delete("/schedule-exceptions/{exception_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def delete_schedule_exception(exception_id: UUID, uow: Uow) -> None:
        await application.delete_schedule_exception(uow, exception_id=exception_id)

    @router.get("/alerts")
    async def get_alerts(uow: Uow) -> AlertsOut:
        return AlertsOut.model_validate(await application.get_alerts(uow))

    @router.get("/slots")
    async def list_slots(
        uow: Uow,
        date_from: Annotated[date, Query()],
        date_to: Annotated[date, Query()],
        room_id: Annotated[UUID | None, Query()] = None,
        specialist_id: Annotated[UUID | None, Query()] = None,
    ) -> list[SlotSummaryOut]:
        """Слоты, начинающиеся в местные даты центра с `date_from` по `date_to` включительно,
        со счётчиками броней."""
        if date_to < date_from:
            raise InvalidPeriod("date_to раньше date_from")
        summaries = await application.list_slots(
            uow,
            starts_from=datetime.combine(date_from, time(), tz),
            starts_before=datetime.combine(date_to + timedelta(days=1), time(), tz),
            room_id=room_id,
            specialist_id=specialist_id,
        )
        return [_summary_out(summary) for summary in summaries]

    @router.get("/slots/{slot_id}")
    async def get_slot(slot_id: UUID, uow: Uow) -> SlotDetailsOut:
        details = await application.get_slot(uow, slot_id=slot_id)
        now = utcnow()
        bookings = [
            SlotBookingOut.model_validate(
                _with(
                    BookingOut.model_validate(booking),
                    client=details.clients.get(booking.client_id),
                    unmarked=booking.is_unmarked(slot_ends_at=details.slot.ends_at, now=now),
                )
            )
            for booking in details.bookings
        ]
        return SlotDetailsOut.model_validate(
            _with(SlotOut.model_validate(details.slot), bookings=bookings)
        )

    @router.post("/slots", status_code=status.HTTP_201_CREATED)
    async def create_slot(body: SlotIn, uow: Uow) -> SlotOut:
        slot = await application.create_slot(uow, **body.model_dump())
        return SlotOut.model_validate(slot)

    @router.put("/slots/{slot_id}/capacity")
    async def change_slot_capacity(slot_id: UUID, body: CapacityIn, uow: Uow) -> SlotOut:
        """Не ниже числа броней, занимающих места (ADR-0053)."""
        slot = await application.change_slot_capacity(uow, slot_id=slot_id, capacity=body.capacity)
        return SlotOut.model_validate(slot)

    @router.post("/slots/{slot_id}/cancellation")
    async def cancel_slot(slot_id: UUID, uow: Uow) -> SlotOut:
        slot = await application.cancel_slot(uow, slot_id=slot_id)
        return SlotOut.model_validate(slot)

    @router.post("/bookings", status_code=status.HTTP_201_CREATED)
    async def book_slot(body: BookingIn, uow: Uow, operator_id: Operator) -> BookingOut:
        booking = await application.book_slot(uow, operator_id=operator_id, **body.model_dump())
        return BookingOut.model_validate(booking)

    @router.get("/bookings/{booking_id}")
    async def get_booking(booking_id: UUID, uow: Uow) -> BookingDetailsOut:
        details = await application.get_booking(uow, booking_id=booking_id)
        return BookingDetailsOut.model_validate(
            _with(
                BookingOut.model_validate(details.booking),
                payments=[PaymentOut.model_validate(p) for p in details.payments],
            )
        )

    @router.put("/bookings/{booking_id}/price")
    async def change_booking_price(
        booking_id: UUID, body: PriceIn, uow: Uow, operator_id: Operator
    ) -> BookingOut:
        booking = await application.change_booking_price(
            uow, operator_id=operator_id, booking_id=booking_id, price_amount=body.price_amount
        )
        return BookingOut.model_validate(booking)

    @router.put("/bookings/{booking_id}/discount")
    async def set_booking_discount(booking_id: UUID, body: DiscountIn, uow: Uow) -> BookingOut:
        booking = await application.set_booking_discount(
            uow, booking_id=booking_id, **body.model_dump()
        )
        return BookingOut.model_validate(booking)

    @router.post("/bookings/{booking_id}/cancellation")
    async def cancel_booking_by_client(booking_id: UUID, uow: Uow) -> BookingOut:
        booking = await application.cancel_booking_by_client(uow, booking_id=booking_id)
        return BookingOut.model_validate(booking)

    @router.post("/bookings/{booking_id}/visit", status_code=status.HTTP_201_CREATED)
    async def mark_visit(booking_id: UUID, uow: Uow, operator_id: Operator) -> VisitOut:
        visit = await application.mark_visit(uow, operator_id=operator_id, booking_id=booking_id)
        return VisitOut.model_validate(visit)

    @router.post("/bookings/{booking_id}/no-show", status_code=status.HTTP_201_CREATED)
    async def mark_no_show(
        booking_id: UUID, body: ReasonIn, uow: Uow, operator_id: Operator
    ) -> RejectionOut:
        rejection = await application.mark_no_show(
            uow, operator_id=operator_id, booking_id=booking_id, reason=body.reason
        )
        return RejectionOut.model_validate(rejection)

    @router.post("/bookings/{booking_id}/payments", status_code=status.HTTP_201_CREATED)
    async def accept_payment(
        booking_id: UUID, body: PaymentIn, uow: Uow, operator_id: Operator
    ) -> PaymentOut:
        payment = await application.accept_payment(
            uow, operator_id=operator_id, booking_id=booking_id, **body.model_dump()
        )
        return PaymentOut.model_validate(payment)

    @router.post("/bookings/{booking_id}/refunds", status_code=status.HTTP_201_CREATED)
    async def refund_payment(
        booking_id: UUID, body: PaymentIn, uow: Uow, operator_id: Operator
    ) -> PaymentOut:
        payment = await application.refund_payment(
            uow, operator_id=operator_id, booking_id=booking_id, **body.model_dump()
        )
        return PaymentOut.model_validate(payment)

    @router.post("/clients", status_code=status.HTTP_201_CREATED)
    async def create_client(body: ClientIn, uow: Uow) -> ClientOut:
        """Телефон уже у другого клиента — 409 (ADR-0055)."""
        client = await application.create_client(uow, **body.model_dump())
        return ClientOut.model_validate(client)

    @router.get("/clients")
    async def find_client(uow: Uow, phone: Annotated[str, Query(max_length=32)]) -> ClientOut:
        client = await application.find_client_by_phone(uow, phone=phone)
        return ClientOut.model_validate(client)

    @router.get("/clients/search")
    async def search_clients(
        uow: Uow,
        q: Annotated[str | None, Query(min_length=2, max_length=200)] = None,
        offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
    ) -> list[ClientBriefOut]:
        """Часть телефона и части ФИО в одной строке, до 20 клиентов (ADR-0055). Без `q` —
        все клиенты по алфавиту ФИО, по 50 за запрос (ADR-0059)."""
        clients = await application.search_clients(uow, query=q, offset=offset)
        return [ClientBriefOut.model_validate(client) for client in clients]

    @router.get("/clients/{client_id}")
    async def get_client(client_id: UUID, uow: Uow) -> ClientOut:
        return ClientOut.model_validate(await application.get_client(uow, client_id=client_id))

    @router.get("/clients/{client_id}/bookings")
    async def list_client_bookings(client_id: UUID, uow: Uow) -> list[ClientBookingOut]:
        """Брони клиента со слотами, сначала самые поздние."""
        entries = await application.list_client_bookings(uow, client_id=client_id)
        return [
            ClientBookingOut.model_validate(
                _with(BookingOut.model_validate(entry.booking), slot=entry.slot)
            )
            for entry in entries
        ]

    @router.post("/clients/{client_id}/anonymization")
    async def anonymize_client(client_id: UUID, uow: Uow) -> ClientOut:
        client = await application.anonymize_client(uow, client_id=client_id)
        return ClientOut.model_validate(client)

    app = FastAPI(
        title="База здоровья — API операторов",
        lifespan=lifespan,
        docs_url="/docs" if docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if docs else None,
    )
    app.include_router(router)

    @app.post(
        f"{PREFIX}/operator-invitations/acceptance",
        status_code=status.HTTP_201_CREATED,
        responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorOut}},
    )
    async def accept_operator_invitation(
        body: InvitationAcceptanceIn, request: Request
    ) -> InvitationAcceptanceOut:
        """Регистрация по приглашению, без токена (ADR-0063): заводит оператора и выдаёт
        ему токен. Код неизвестен, принят или истёк — 401, как неверный токен."""
        operator = OperatorEntity(full_name=body.full_name.strip(), phone=body.phone or None)
        token = new_secret()
        accepted = await operator_access.accept_invitation(
            code_hash=digest(body.code), operator=operator, token_hash=digest(token), at=utcnow()
        )
        if not accepted:
            raise Unauthorized("Приглашение недействительно: истекло, уже принято или неверно")
        remember_operator(request, operator.id)
        return InvitationAcceptanceOut(
            operator_id=operator.id, full_name=operator.full_name, token=token
        )

    @app.post(
        f"{PREFIX}/calls/entry",
        responses={
            status.HTTP_401_UNAUTHORIZED: {"model": ErrorOut},
            status.HTTP_409_CONFLICT: {"model": ErrorOut},
            status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorOut},
        },
    )
    async def enter_call_as_client(body: CallEntryIn) -> CallEntryOut:
        """Вход клиента по ссылке, без токена (ADR-0065). Код неизвестен, ссылка истекла
        или звонок завершён — 401, одинаково для всех причин, как у приглашения."""
        enabled = enabled_calls()
        link = await enabled.links.enter_by_code(
            digest(body.code), at=utcnow(), max_duration=enabled.settings.max_duration
        )
        if link is None:
            raise Unauthorized("Ссылка недействительна: истекла, звонок завершён или неверна")
        if link.kind == CallKind.INDIVIDUAL:
            return _entry(enabled, link, CLIENT, CLIENT_NAME)
        name = (body.name or "").strip()
        if not name or body.device is None:
            raise CallNameRequired("Для группового звонка нужно имя")
        identity = group_client_identity(link.room, body.device)
        # Лимит считает API, а не LiveKit (`max_participants`): тренер должен войти и в
        # полную группу. Двое, вошедшие одновременно на последнее место, войдут оба.
        present = await enabled.rooms.participants(link.room)
        clients = {each for each in present if each.startswith(GROUP_CLIENT_PREFIX)}
        if identity not in clients and len(clients) >= enabled.settings.group_size:
            raise CallGroupFull("В группе нет мест")
        return _entry(enabled, link, identity, name)

    app.middleware("http")(access_log_middleware(access_log))
    _add_error_handlers(app)
    return app


def create_app_from_env(env: Mapping[str, str] | None = None, *, docs: bool = False) -> FastAPI:
    """Точка сборки: PostgreSQL и настройки из окружения (ADR-0042, ADR-0046)."""
    env = os.environ if env is None else env
    engine = create_async_engine(config.database_url(env))
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    calls = _calls_from_env(env, session_factory)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        sweeper = None if calls is None else asyncio.create_task(end_overdue_calls(calls))
        yield
        if sweeper is not None:
            sweeper.cancel()
        await engine.dispose()

    return create_app(
        uow_factory=lambda: SqlUnitOfWork(session_factory),
        operator_access=SqlOperatorAccess(session_factory),
        tz=config.timezone(env),
        access_log=SqlAccessLog(session_factory),
        calls=calls,
        docs=docs,
        lifespan=lifespan,
    )


def _calls_from_env(
    env: Mapping[str, str], session_factory: async_sessionmaker[AsyncSession]
) -> Calls | None:
    livekit = config.livekit(env)
    if livekit is None:
        return None
    return Calls(
        links=SqlCallLinks(session_factory),
        rooms=LiveKitRooms(
            url=livekit["BOW_LIVEKIT_URL"],
            api_url=livekit["BOW_LIVEKIT_API_URL"],
            api_key=livekit["BOW_LIVEKIT_API_KEY"],
            api_secret=livekit["BOW_LIVEKIT_API_SECRET"],
        ),
        settings=CallSettings(
            link_ttl=config.call_link_ttl(env),
            max_duration=config.call_max_duration(env),
            group_size=config.call_group_size(env),
        ),
    )


def _entry(calls: Calls, link: CallLink, identity: str, name: str) -> CallEntryOut:
    return CallEntryOut(
        url=calls.rooms.url,
        token=calls.rooms.entry_token(room=link.room, identity=identity, name=name),
        kind=link.kind,
        ends_at=link.deadline(calls.settings.max_duration),
    )


def _with(base: BaseModel, **extra: object) -> dict[str, object]:
    """Поля ответа `base` и вложенные данные для ответа-наследника."""
    return {**base.model_dump(), **extra}


def _summary_out(summary: application.SlotSummary) -> SlotSummaryOut:
    return SlotSummaryOut.model_validate(
        _with(
            SlotOut.model_validate(summary.slot),
            occupied=summary.occupied,
            needs_attention=summary.needs_attention,
            unmarked=summary.unmarked,
        )
    )


def _rule_change_out(change: application.ScheduleRuleChange) -> ScheduleRuleChangeOut:
    return ScheduleRuleChangeOut(
        ended=ScheduleRuleOut.model_validate(change.ended) if change.ended else None,
        rule=ScheduleRuleOut.model_validate(change.rule) if change.rule else None,
        created_slots=[SlotOut.model_validate(slot) for slot in change.created],
        deleted_slots=[SlotOut.model_validate(slot) for slot in change.deleted],
        kept_slots=[_summary_out(summary) for summary in change.kept],
    )


def _add_error_handlers(app: FastAPI) -> None:
    def handler(code: int, headers: dict[str, str] | None = None) -> ExceptionHandler:
        async def respond(_: Request, error: Exception) -> JSONResponse:
            body = ErrorOut(error=type(error).__name__, detail=str(error))
            return JSONResponse(body.model_dump(), status_code=code, headers=headers)

        return respond

    app.add_exception_handler(
        Unauthorized, handler(status.HTTP_401_UNAUTHORIZED, {"WWW-Authenticate": "Bearer"})
    )
    app.add_exception_handler(Forbidden, handler(status.HTTP_403_FORBIDDEN))
    app.add_exception_handler(CallsDisabled, handler(status.HTTP_503_SERVICE_UNAVAILABLE))
    app.add_exception_handler(NotFound, handler(status.HTTP_404_NOT_FOUND))
    app.add_exception_handler(Conflict, handler(status.HTTP_409_CONFLICT))
    app.add_exception_handler(DomainError, handler(status.HTTP_422_UNPROCESSABLE_CONTENT))
