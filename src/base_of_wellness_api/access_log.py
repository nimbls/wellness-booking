"""Журнал доступа операторов: каждый запрос с действующим токеном (ADR-0051)."""

import logging
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from typing import Protocol
from uuid import UUID

from fastapi import Request, Response

from base_of_wellness.domain import utcnow

# Срок хранения записей; старые удаляет команда `purge-access-log` (ADR-0051).
RETENTION = timedelta(days=365)

# Длины, сверх которых значения обрезаются: журнал не должен расти от одного запроса.
MAX_QUERY = 2048
MAX_USER_AGENT = 512

logger = logging.getLogger(__name__)


class AccessLog(Protocol):
    async def write(
        self,
        *,
        at: datetime,
        operator_id: UUID,
        method: str,
        path: str,
        query: str | None,
        status_code: int,
        ip: str | None,
        user_agent: str | None,
    ) -> None: ...

    async def purge_before(self, moment: datetime) -> int: ...


def remember_operator(request: Request, operator_id: UUID) -> None:
    """Проверка токена отмечает оператора на запросе — по отметке запрос попадает в журнал."""
    request.state.operator_id = operator_id


def access_log_middleware(
    access_log: AccessLog,
) -> Callable[[Request, Callable[[Request], Awaitable[Response]]], Awaitable[Response]]:
    async def middleware(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        try:
            response = await call_next(request)
        except Exception:
            await _write(access_log, request, status_code=500)
            raise
        await _write(access_log, request, status_code=response.status_code)
        return response

    return middleware


async def _write(access_log: AccessLog, request: Request, *, status_code: int) -> None:
    operator_id: UUID | None = getattr(request.state, "operator_id", None)
    if operator_id is None:
        # Без действующего токена — не в журнал: запросы посторонних видны в логах nginx.
        return
    query = request.url.query or None
    user_agent = request.headers.get("user-agent")
    try:
        await access_log.write(
            at=utcnow(),
            operator_id=operator_id,
            method=request.method,
            path=request.url.path,
            query=query[:MAX_QUERY] if query else None,
            status_code=status_code,
            ip=request.client.host if request.client else None,
            user_agent=user_agent[:MAX_USER_AGENT] if user_agent else None,
        )
    except Exception:
        # Ответ оператору уже готов, изменения сценария сохранены: сбой журнала не должен
        # превращать их в ошибку. Он виден в логе процесса.
        logger.exception(
            "Не удалось записать журнал доступа: %s %s", request.method, request.url.path
        )
