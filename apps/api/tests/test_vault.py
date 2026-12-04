import os
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from cleo.application.ports import VaultRepository
from cleo.infrastructure.models import VaultEntry
from cleo.infrastructure.vault import InMemoryVaultRepository, PostgresVaultRepository

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)


async def test_in_memory_saves_and_loads() -> None:
    vault: VaultRepository = InMemoryVaultRepository(clock=lambda: NOW)

    await vault.save("thread-1", {"[DNI_1]": "45879632"})

    assert await vault.load("thread-1") == {"[DNI_1]": "45879632"}
    assert await vault.load("thread-2") == {}


async def test_in_memory_expired_entries_are_not_returned() -> None:
    now = [NOW]
    vault = InMemoryVaultRepository(clock=lambda: now[0])
    await vault.save("thread-1", {"[DNI_1]": "45879632"})

    now[0] = NOW + timedelta(days=31)

    assert await vault.load("thread-1") == {}


async def test_in_memory_keeps_the_first_value_of_a_tag() -> None:
    vault = InMemoryVaultRepository(clock=lambda: NOW)
    await vault.save("thread-1", {"[DNI_1]": "45879632"})
    await vault.save("thread-1", {"[DNI_1]": "00000000"})

    assert await vault.load("thread-1") == {"[DNI_1]": "45879632"}


postgres = pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture
async def sessions() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    assert TEST_DATABASE_URL is not None
    engine = create_async_engine(TEST_DATABASE_URL)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


@postgres
async def test_postgres_stores_ciphertext_and_reads_with_the_key(
    sessions: async_sessionmaker[AsyncSession],
) -> None:
    key = Fernet.generate_key().decode()
    thread = f"test-{uuid.uuid4()}"
    vault = PostgresVaultRepository(sessions, key)

    await vault.save(thread, {"[DNI_1]": "45879632"})

    async with sessions() as session:
        row = (
            await session.scalars(select(VaultEntry).where(VaultEntry.thread_id == thread))
        ).one()
    assert b"45879632" not in row.ciphertext
    assert await vault.load(thread) == {"[DNI_1]": "45879632"}
    with pytest.raises(InvalidToken):
        await PostgresVaultRepository(sessions, Fernet.generate_key().decode()).load(thread)


@postgres
async def test_postgres_expired_entries_are_not_returned(
    sessions: async_sessionmaker[AsyncSession],
) -> None:
    key = Fernet.generate_key().decode()
    thread = f"test-{uuid.uuid4()}"
    await PostgresVaultRepository(sessions, key, clock=lambda: NOW).save(
        thread, {"[DNI_1]": "45879632"}
    )

    later = PostgresVaultRepository(sessions, key, clock=lambda: NOW + timedelta(days=31))

    assert await later.load(thread) == {}
