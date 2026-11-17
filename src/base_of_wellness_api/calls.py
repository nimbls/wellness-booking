"""Видеозвонки владельца с клиентом через LiveKit (ADR-0065).

Ссылка устроена как приглашение оператора (ADR-0063): код после `#`, в БД — SHA-256.
LiveKit пускает в комнату по JWT, подписанному ключом API; JWT выдаёт только этот API.
JWT проверяется лишь при входе, поэтому завершённый звонок рвёт удаление комнаты.
"""

import asyncio
import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from livekit import api as livekit

from base_of_wellness.adapters.call_links import CallLink
from base_of_wellness.domain import new_id, utcnow

log = logging.getLogger(__name__)

# Срок JWT на вход. Подключённому участнику LiveKit продлевает его сам.
ENTRY_TTL = timedelta(minutes=10)
# Сколько ссылок владельца отдаёт список.
LIST_LIMIT = 100
# Как часто фоновая задача ищет звонки, у которых вышло время.
SWEEP_INTERVAL = 30

# Постоянные имена участников: повторный вход с тем же именем LiveKit отключает прежнее
# подключение, поэтому в комнате не бывает двух клиентов (ADR-0065).
TRAINER = "trainer"
CLIENT = "client"
DISPLAY_NAMES = {TRAINER: "Тренер", CLIENT: "Клиент"}


class CallStatus(StrEnum):
    WAITING = "waiting"  # тренер ещё не входил, ссылка действует
    STARTED = "started"  # тренер вошёл, время звонка идёт
    ENDED = "ended"  # завершён тренером или по времени
    EXPIRED = "expired"  # срок ссылки вышел до входа тренера


@dataclass(frozen=True)
class CallSettings:
    link_ttl: timedelta
    max_duration: timedelta


class CallLinks(Protocol):
    async def create(self, link: CallLink, *, code_hash: str) -> None: ...

    async def list_created_by(self, operator_id: UUID, *, limit: int) -> list[CallLink]:
        """Ссылки оператора, сначала новые."""
        ...

    async def enter_by_code(
        self, code_hash: str, *, at: datetime, max_duration: timedelta
    ) -> CallLink | None:
        """Ссылка, по которой сейчас можно войти; иначе `None`."""
        ...

    async def enter_as_creator(
        self, link_id: UUID, operator_id: UUID, *, at: datetime, max_duration: timedelta
    ) -> CallLink | None:
        """Ссылка оператора; если по ней можно войти и звонок не начат — начинает его.
        `None` — ссылки нет или она чужая."""
        ...

    async def end(self, link_id: UUID, operator_id: UUID, *, at: datetime) -> CallLink | None:
        """Завершает ссылку оператора; повтор ничего не меняет. `None` — ссылки нет."""
        ...

    async def end_overdue(self, *, at: datetime, max_duration: timedelta) -> list[CallLink]:
        """Завершает звонки, у которых вышло время, и возвращает их."""
        ...


class CallRooms(Protocol):
    @property
    def url(self) -> str:
        """Адрес LiveKit для браузера, `wss://…`."""
        ...

    def entry_token(self, *, room: str, identity: str) -> str: ...

    async def close(self, room: str) -> None:
        """Удаляет комнату и отключает участников. Комнаты нет — ничего не делает."""
        ...


class LiveKitRooms:
    def __init__(self, *, url: str, api_url: str, api_key: str, api_secret: str) -> None:
        self._url = url
        self._api_url = api_url
        self._api_key = api_key
        self._api_secret = api_secret

    @property
    def url(self) -> str:
        return self._url

    def entry_token(self, *, room: str, identity: str) -> str:
        return (
            livekit.AccessToken(self._api_key, self._api_secret)
            .with_identity(identity)
            .with_name(DISPLAY_NAMES[identity])
            .with_ttl(ENTRY_TTL)
            .with_grants(
                livekit.VideoGrants(
                    room_join=True,
                    room=room,
                    can_publish=True,
                    can_subscribe=True,
                    can_publish_data=False,
                )
            )
            .to_jwt()
        )

    async def close(self, room: str) -> None:
        async with livekit.LiveKitAPI(
            self._api_url, self._api_key, self._api_secret, failover=False
        ) as client:
            try:
                await client.room.delete_room(livekit.DeleteRoomRequest(room=room))
            except livekit.TwirpError as error:
                if error.code != livekit.TwirpErrorCode.NOT_FOUND:
                    raise


@dataclass(frozen=True)
class Calls:
    links: CallLinks
    rooms: CallRooms
    settings: CallSettings


def new_link(*, operator_id: UUID, ttl: timedelta) -> CallLink:
    now = utcnow()
    return CallLink(
        id=new_id(),
        created_by_operator_id=operator_id,
        room=f"call-{secrets.token_hex(16)}",
        created_at=now,
        expires_at=now + ttl,
    )


def status_of(link: CallLink, *, at: datetime, max_duration: timedelta) -> CallStatus:
    if link.ended_at is not None:
        return CallStatus.ENDED
    if link.started_at is not None and not link.is_open(at, max_duration):
        return CallStatus.ENDED  # время вышло, фоновая задача ещё не отметила
    if link.started_at is not None:
        return CallStatus.STARTED
    return CallStatus.WAITING if link.is_open(at, max_duration) else CallStatus.EXPIRED


async def end_overdue_calls(calls: Calls) -> None:
    """Фоновая задача API: рвёт звонки, у которых вышло время (ADR-0065). Сбой одного
    прохода не останавливает следующие."""
    while True:
        try:
            ended = await calls.links.end_overdue(
                at=utcnow(), max_duration=calls.settings.max_duration
            )
            for link in ended:
                await calls.rooms.close(link.room)
        except Exception:
            log.exception("Не удалось завершить звонки по времени")
        await asyncio.sleep(SWEEP_INTERVAL)
