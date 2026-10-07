"""Тесты адаптера на живом PostgreSQL. Без `DB_URL` пропускаются; CI его задаёт.

Схема создаётся миграциями Alembic, после каждого теста таблицы очищаются.
"""

import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from base_of_wellness.adapters.db import SqlUnitOfWork
from base_of_wellness.adapters.db.tables import Base

_ALEMBIC_INI = Path(__file__).parents[3] / "alembic.ini"


@pytest.fixture(scope="session")
def db_url() -> str:
    url = os.environ.get("DB_URL")
    if not url:
        pytest.skip("DB_URL не задан: тесты адаптера БД пропущены")
    config = Config(str(_ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    return url


@pytest.fixture
async def session_factory(db_url: str) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine(db_url)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
        async with engine.begin() as connection:
            await connection.execute(text(f"TRUNCATE {tables} CASCADE"))
        await engine.dispose()


@pytest.fixture
def uow(session_factory: async_sessionmaker[AsyncSession]) -> SqlUnitOfWork:
    return SqlUnitOfWork(session_factory)
