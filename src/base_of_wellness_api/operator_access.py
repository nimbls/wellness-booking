"""Токены и приглашения операторов (ADR-0063): служебные записи транспорта, как журнал
доступа (ADR-0051). В хранилище — только SHA-256 токена и кода приглашения."""

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Protocol
from uuid import UUID

from base_of_wellness.domain import Operator, OperatorRole

# Срок приглашения по умолчанию и наибольший (ADR-0063).
INVITATION_TTL = timedelta(hours=72)
MAX_INVITATION_TTL = timedelta(hours=168)

# 32 случайных байта: столько же, сколько у токена оператора (ADR-0046).
SECRET_BYTES = 32


class OperatorAccess(Protocol):
    async def operator_for_token(self, token_hash: str) -> UUID | None:
        """Оператор действующего токена: токен не отозван, оператор активен и не удалён."""
        ...

    async def get_operator(self, operator_id: UUID) -> Operator | None:
        """Оператор с ролью (ADR-0064); `None` — оператора нет или он удалён."""
        ...

    async def set_role(self, operator_id: UUID, role: OperatorRole, *, at: datetime) -> bool:
        """`False` — оператора нет."""
        ...

    async def create_invitation(
        self, *, code_hash: str, created_at: datetime, expires_at: datetime
    ) -> None: ...

    async def accept_invitation(
        self, *, code_hash: str, operator: Operator, token_hash: str, at: datetime
    ) -> bool:
        """Заводит оператора с токеном и помечает приглашение принятым — одной транзакцией.
        `False` — приглашения нет, оно принято или истекло; тогда ничего не меняется."""
        ...

    async def add_token(self, *, operator_id: UUID, token_hash: str, at: datetime) -> bool:
        """Токен существующему оператору. `False` — такой токен уже есть."""
        ...

    async def list_operators(self) -> list[tuple[Operator, int]]:
        """Все операторы, кроме удалённых, с числом действующих токенов."""
        ...

    async def revoke_operator(self, operator_id: UUID, *, at: datetime) -> int | None:
        """Отзывает все токены и снимает `is_active`. Число отозванных токенов; `None` —
        оператора нет."""
        ...


def new_secret() -> str:
    return secrets.token_urlsafe(SECRET_BYTES)


def digest(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()
