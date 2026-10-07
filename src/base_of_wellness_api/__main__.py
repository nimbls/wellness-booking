"""Командная строка: `python -m base_of_wellness_api <команда>`.

- `serve` — HTTP API для операторов (ADR-0044).
- `generate-slots`, `mark-overdue` — регулярные команды для cron (ADR-0023, ADR-0046).
- `openapi` — схема API в файл, из неё генерируются типы веб-интерфейса (ADR-0049).
"""

import argparse
import asyncio
import json
import os
import sys
from collections.abc import Mapping
from datetime import UTC, date, timedelta
from pathlib import Path

import uvicorn
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from base_of_wellness import application
from base_of_wellness.adapters.db import SqlUnitOfWork
from base_of_wellness.adapters.memory import MemoryStore, MemoryUnitOfWork
from base_of_wellness.domain import utcnow
from base_of_wellness_api import config
from base_of_wellness_api.app import create_app, create_app_from_env


def main(argv: list[str] | None = None, env: Mapping[str, str] | None = None) -> int:
    env = os.environ if env is None else env
    args = _parser().parse_args(argv)
    try:
        if args.command == "serve":
            uvicorn.run(create_app_from_env(env), host=args.host, port=args.port)
        elif args.command == "openapi":
            _write_openapi(args.output)
        elif args.command == "generate-slots":
            asyncio.run(_generate_slots(env, days=args.days, date_to=args.date_to))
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

    generate = commands.add_parser(
        "generate-slots", help="слоты из правил расписания с сегодняшней местной даты"
    )
    horizon = generate.add_mutually_exclusive_group(required=True)
    horizon.add_argument("--days", type=_days, help="горизонт в днях от сегодняшней даты")
    horizon.add_argument("--date-to", type=date.fromisoformat, help="последняя дата, ГГГГ-ММ-ДД")

    commands.add_parser("mark-overdue", help="перевести просроченные заявки в overdue")

    openapi = commands.add_parser("openapi", help="схема API в формате OpenAPI")
    openapi.add_argument("--output", type=Path, required=True, help="путь к JSON-файлу")
    return parser


def _days(raw: str) -> int:
    days = int(raw)
    if days < 0:
        raise argparse.ArgumentTypeError("число дней не может быть отрицательным")
    return days


def _write_openapi(output: Path) -> None:
    """Схема не зависит от хранилища, токенов и пояса — приложение собирается без БД."""
    store = MemoryStore()
    app = create_app(uow_factory=lambda: MemoryUnitOfWork(store), operator_tokens={}, tz=UTC)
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


if __name__ == "__main__":
    sys.exit(main())
