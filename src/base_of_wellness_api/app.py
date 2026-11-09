"""HTTP API для операторов над сценариями `base_of_wellness.application` (ADR-0044, ADR-0046)."""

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
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from base_of_wellness import application
from base_of_wellness.adapters.db import SqlAccessLog, SqlOperatorAccess, SqlUnitOfWork
from base_of_wellness.application import Conflict, NotFound
from base_of_wellness.domain import DomainError, InquiryStatus, utcnow
from base_of_wellness.domain import Operator as OperatorEntity
from base_of_wellness.ports import UnitOfWork
from base_of_wellness_api import config
from base_of_wellness_api.access_log import (
    AccessLog,
    access_log_middleware,
    remember_operator,
)
from base_of_wellness_api.operator_access import OperatorAccess, digest, new_secret
from base_of_wellness_api.schemas import (
    AlertsOut,
    BookingDetailsOut,
    BookingIn,
    BookingOut,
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


def create_app(
    *,
    uow_factory: Callable[[], UnitOfWork],
    operator_access: OperatorAccess,
    tz: tzinfo,
    access_log: AccessLog,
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

    router = APIRouter(prefix=PREFIX, dependencies=[Depends(current_operator)])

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

    app.middleware("http")(access_log_middleware(access_log))
    _add_error_handlers(app)
    return app


def create_app_from_env(env: Mapping[str, str] | None = None, *, docs: bool = False) -> FastAPI:
    """Точка сборки: PostgreSQL и настройки из окружения (ADR-0042, ADR-0046)."""
    env = os.environ if env is None else env
    engine = create_async_engine(config.database_url(env))
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    return create_app(
        uow_factory=lambda: SqlUnitOfWork(session_factory),
        operator_access=SqlOperatorAccess(session_factory),
        tz=config.timezone(env),
        access_log=SqlAccessLog(session_factory),
        docs=docs,
        lifespan=lifespan,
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
    app.add_exception_handler(NotFound, handler(status.HTTP_404_NOT_FOUND))
    app.add_exception_handler(Conflict, handler(status.HTTP_409_CONFLICT))
    app.add_exception_handler(DomainError, handler(status.HTTP_422_UNPROCESSABLE_CONTENT))
