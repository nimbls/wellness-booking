"""Командная строка: `python -m base_of_wellness_api <команда>`.

- `serve` — HTTP API для операторов (ADR-0044).
- `generate-slots`, `mark-overdue` — регулярные команды для cron (ADR-0023, ADR-0046).
- `purge-access-log` — удаление записей журнала доступа старше срока хранения, для cron
  (ADR-0051).
- `openapi` — схема API в файл, из неё генерируются типы веб-интерфейса (ADR-0050).
- `invite-operator`, `list-operators`, `revoke-operator`, `import-operator-tokens` —
  доступ операторов (ADR-0063). По HTTP их нет: выдавать доступ может только владелец
  сервера (ADR-0053).
- `set-operator-role` — роль оператора: `owner` открывает функции владельца (ADR-0064).
"""

import argparse
import asyncio
import json
import os
import sys
from collections.abc import Mapping
from datetime import UTC, date, timedelta
from pathlib import Path
from uuid import UUID

import uvicorn
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from base_of_wellness import application
from base_of_wellness.adapters.db import SqlAccessLog, SqlOperatorAccess, SqlUnitOfWork
from base_of_wellness.adapters.memory import (
    MemoryAccessLog,
    MemoryOperatorAccess,
    MemoryStore,
    MemoryUnitOfWork,
)
from base_of_wellness.domain import OperatorRole, utcnow
from base_of_wellness_api import config
from base_of_wellness_api.access_log import RETENTION
from base_of_wellness_api.app import create_app, create_app_from_env
from base_of_wellness_api.operator_access import (
    INVITATION_TTL,
    MAX_INVITATION_TTL,
    digest,
    new_secret,
)


def main(argv: list[str] | None = None, env: Mapping[str, str] | None = None) -> int:
    env = os.environ if env is None else env
    args = _parser().parse_args(argv)
    try:
        if args.command == "serve":
            uvicorn.run(create_app_from_env(env, docs=args.docs), host=args.host, port=args.port)
        elif args.command == "openapi":
            _write_openapi(args.output)
        elif args.command == "generate-slots":
            asyncio.run(_generate_slots(env, days=args.days, date_to=args.date_to))
        elif args.command == "purge-access-log":
            asyncio.run(_purge_access_log(env))
        elif args.command == "invite-operator":
            asyncio.run(_invite_operator(env, hours=args.hours, base_url=args.base_url))
        elif args.command == "list-operators":
            asyncio.run(_list_operators(env))
        elif args.command == "revoke-operator":
            return asyncio.run(_revoke_operator(env, args.operator_id))
        elif args.command == "set-operator-role":
            return asyncio.run(_set_operator_role(env, args.operator_id, args.role))
        elif args.command == "import-operator-tokens":
            asyncio.run(_import_operator_tokens(env))
        else:
            asyncio.run(_mark_overdue(env))
    except config.ConfigError as error:
        print(error, file=sys.stderr)
        return 2
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m base_of_wellness_api")
    commands = parser.add_subparsers(dest="command", required=True)

    serve = commands.add_parser("serve", help="HTTP API для операторов")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument(
        "--docs", action="store_true", help="открыть /docs и /openapi.json — только для разработки"
    )

    generate = commands.add_parser(
        "generate-slots", help="слоты из правил расписания с сегодняшней местной даты"
    )
    horizon = generate.add_mutually_exclusive_group(required=True)
    horizon.add_argument("--days", type=_days, help="горизонт в днях от сегодняшней даты")
    horizon.add_argument("--date-to", type=date.fromisoformat, help="последняя дата, ГГГГ-ММ-ДД")

    commands.add_parser("mark-overdue", help="перевести просроченные заявки в overdue")
    commands.add_parser("purge-access-log", help="удалить записи журнала доступа старше года")

    invite = commands.add_parser(
        "invite-operator", help="одноразовая ссылка, по которой сотрудник заводит себе доступ"
    )
    invite.add_argument(
        "--hours",
        type=_hours,
        default=int(INVITATION_TTL.total_seconds()) // 3600,
        help="сколько часов действует ссылка (по умолчанию 72, не больше 168)",
    )
    invite.add_argument(
        "--base-url", default="https://example.com", help="адрес сайта без / в конце"
    )

    commands.add_parser("list-operators", help="операторы и число их действующих токенов")

    revoke = commands.add_parser(
        "revoke-operator", help="отозвать все токены оператора и выключить его"
    )
    revoke.add_argument("operator_id", type=UUID)

    role = commands.add_parser(
        "set-operator-role", help="роль оператора: owner — владелец, operator — оператор"
    )
    role.add_argument("operator_id", type=UUID)
    role.add_argument("role", type=OperatorRole, choices=list(OperatorRole))

    commands.add_parser(
        "import-operator-tokens", help="перенести токены из BOW_OPERATOR_TOKENS в БД"
    )

    openapi = commands.add_parser("openapi", help="схема API в формате OpenAPI")
    openapi.add_argument("--output", type=Path, required=True, help="путь к JSON-файлу")
    return parser


def _days(raw: str) -> int:
    days = int(raw)
    if days < 0:
        raise argparse.ArgumentTypeError("число дней не может быть отрицательным")
    return days


def _hours(raw: str) -> int:
    hours = int(raw)
    if not 1 <= hours <= MAX_INVITATION_TTL.total_seconds() // 3600:
        raise argparse.ArgumentTypeError("срок — от 1 до 168 часов")
    return hours


def _write_openapi(output: Path) -> None:
    """Схема не зависит от хранилища, журнала, токенов и пояса — приложение собирается
    без БД."""
    store = MemoryStore()
    app = create_app(
        uow_factory=lambda: MemoryUnitOfWork(store),
        operator_access=MemoryOperatorAccess(store),
        tz=UTC,
        access_log=MemoryAccessLog(),
    )
    text = json.dumps(app.openapi(), ensure_ascii=False, indent=2)
    output.write_text(text + "\n", encoding="utf-8", newline="\n")


async def _generate_slots(
    env: Mapping[str, str], *, days: int | None, date_to: date | None
) -> None:
    tz = config.timezone(env)
    if date_to is None:
        assert days is not None
        date_to = utcnow().astimezone(tz).date() + timedelta(days=days)
    engine = create_async_engine(config.database_url(env))
    try:
        result = await application.generate_slots(
            SqlUnitOfWork(async_sessionmaker(engine, expire_on_commit=False)),
            date_to=date_to,
            tz=tz,
        )
    finally:
        await engine.dispose()
    print(f"Создано слотов: {len(result.created)} (по {date_to.isoformat()})")
    for rule_id in result.skipped_rule_ids:
        print(f"Пропущено правило {rule_id}: специалист не связан с услугой или залом")


async def _mark_overdue(env: Mapping[str, str]) -> None:
    processing_days = config.inquiry_processing_days(env)
    engine = create_async_engine(config.database_url(env))
    try:
        marked = await application.mark_overdue_inquiries(
            SqlUnitOfWork(async_sessionmaker(engine, expire_on_commit=False)),
            processing_days=processing_days,
        )
    finally:
        await engine.dispose()
    print(f"Заявок переведено в overdue: {len(marked)}")


async def _purge_access_log(env: Mapping[str, str]) -> None:
    engine = create_async_engine(config.database_url(env))
    try:
        purged = await SqlAccessLog(
            async_sessionmaker(engine, expire_on_commit=False)
        ).purge_before(utcnow() - RETENTION)
    finally:
        await engine.dispose()
    print(f"Удалено записей журнала доступа: {purged}")


def _operator_access(env: Mapping[str, str]) -> tuple[SqlOperatorAccess, AsyncEngine]:
    engine = create_async_engine(config.database_url(env))
    return SqlOperatorAccess(async_sessionmaker(engine, expire_on_commit=False)), engine


async def _invite_operator(env: Mapping[str, str], *, hours: int, base_url: str) -> None:
    access, engine = _operator_access(env)
    code = new_secret()
    now = utcnow()
    expires_at = now + timedelta(hours=hours)
    try:
        await access.create_invitation(
            code_hash=digest(code), created_at=now, expires_at=expires_at
        )
    finally:
        await engine.dispose()
    print(f"{base_url.rstrip('/')}/app/join#{code}")
    print(f"Действует до {expires_at.isoformat(timespec='minutes')}, один раз.", file=sys.stderr)


async def _list_operators(env: Mapping[str, str]) -> None:
    access, engine = _operator_access(env)
    try:
        accounts = await access.list_operators()
    finally:
        await engine.dispose()
    for operator, active_tokens in accounts:
        state = "активен" if operator.is_active else "выключен"
        phone = operator.phone or "—"
        print(
            f"{operator.id}  {operator.full_name}  {phone}  {operator.role}, {state},"
            f" токенов: {active_tokens}"
        )


async def _revoke_operator(env: Mapping[str, str], operator_id: UUID) -> int:
    access, engine = _operator_access(env)
    try:
        revoked = await access.revoke_operator(operator_id, at=utcnow())
    finally:
        await engine.dispose()
    if revoked is None:
        print(f"Оператора {operator_id} нет", file=sys.stderr)
        return 1
    print(f"Оператор {operator_id} выключен, отозвано токенов: {revoked}")
    return 0


async def _set_operator_role(env: Mapping[str, str], operator_id: UUID, role: OperatorRole) -> int:
    access, engine = _operator_access(env)
    try:
        found = await access.set_role(operator_id, role, at=utcnow())
    finally:
        await engine.dispose()
    if not found:
        print(f"Оператора {operator_id} нет", file=sys.stderr)
        return 1
    print(f"Оператор {operator_id}: роль {role}")
    return 0


async def _import_operator_tokens(env: Mapping[str, str]) -> None:
    """Перенос `BOW_OPERATOR_TOKENS` в БД (ADR-0063). Повтор ничего не меняет."""
    tokens = config.operator_tokens(env)
    access, engine = _operator_access(env)
    now = utcnow()
    added = 0
    try:
        for token, operator_id in tokens.items():
            added += await access.add_token(
                operator_id=operator_id, token_hash=digest(token), at=now
            )
    finally:
        await engine.dispose()
    print(f"Перенесено токенов: {added} из {len(tokens)}")


if __name__ == "__main__":
    sys.exit(main())
