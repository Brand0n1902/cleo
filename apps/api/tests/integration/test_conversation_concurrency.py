"""Concurrency guarantees with real, separate connections (skipped without TEST_DATABASE_URL).

These tests must commit so the other connection sees the rows; they delete what they created.
"""

import asyncio
import os
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from cleo.infrastructure import conversations

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL is not set")


@dataclass
class World:
    sessions: async_sessionmaker[AsyncSession]
    tenant_id: uuid.UUID
    thread_id: uuid.UUID
    handoff_id: uuid.UUID
    advisors: tuple[uuid.UUID, uuid.UUID]


async def _insert(engine: AsyncEngine) -> World:
    async with engine.begin() as db:
        tenant_id = (
            await db.execute(
                text(
                    "INSERT INTO cleo.tenants (slug, name, assistant_name, timezone, "
                    "business_days, opens_at, closes_at) VALUES (:s, 'Empresa Carrera', 'Cléo', "
                    "'America/Lima', ARRAY['MON'], '09:00', '18:00') RETURNING id"
                ),
                {"s": f"carrera-{uuid.uuid4().hex[:8]}"},
            )
        ).scalar_one()
        advisors = []
        for _ in range(2):
            advisors.append(
                (
                    await db.execute(
                        text(
                            "INSERT INTO cleo.users (tenant_id, first_name, paternal_surname, "
                            "document_type, document_number, email) VALUES (:t, 'Ana', 'Ríos', "
                            "'DNI', :d, :e) RETURNING id"
                        ),
                        {
                            "t": tenant_id,
                            "d": uuid.uuid4().hex[:8],
                            "e": f"{uuid.uuid4().hex[:8]}@empresacarrera.example",
                        },
                    )
                ).scalar_one()
            )
        thread_id = (
            await db.execute(
                text("INSERT INTO cleo.threads (tenant_id) VALUES (:t) RETURNING id"),
                {"t": tenant_id},
            )
        ).scalar_one()
        handoff_id = (
            await db.execute(
                text(
                    "INSERT INTO cleo.handoffs (tenant_id, thread_id, kind, reason) "
                    "VALUES (:t, :th, 'LIVE', 'prueba') RETURNING id"
                ),
                {"t": tenant_id, "th": thread_id},
            )
        ).scalar_one()
    return World(
        async_sessionmaker(engine, expire_on_commit=False),
        tenant_id,
        thread_id,
        handoff_id,
        (advisors[0], advisors[1]),
    )


async def _delete(engine: AsyncEngine, world: World) -> None:
    async with engine.begin() as db:
        params = {"t": world.tenant_id, "th": world.thread_id}
        await db.execute(text("DELETE FROM cleo.messages WHERE thread_id = :th"), params)
        await db.execute(text("DELETE FROM cleo.handoffs WHERE tenant_id = :t"), params)
        await db.execute(text("DELETE FROM cleo.threads WHERE tenant_id = :t"), params)
        await db.execute(text("DELETE FROM cleo.users WHERE tenant_id = :t"), params)
        await db.execute(text("DELETE FROM cleo.tenants WHERE id = :t"), params)


@pytest.fixture
async def world() -> AsyncIterator[World]:
    assert TEST_DATABASE_URL is not None
    engine = create_async_engine(TEST_DATABASE_URL, pool_size=5)
    created = await _insert(engine)
    try:
        yield created
    finally:
        await _delete(engine, created)
        await engine.dispose()


async def test_concurrent_writers_get_unique_consecutive_seq(world: World) -> None:
    async def writer(author: str) -> None:
        for number in range(10):
            async with world.sessions() as session:
                await conversations.append_message(
                    session, world.thread_id, author, f"{author} {number}"
                )
                await session.commit()

    await asyncio.gather(writer("CUSTOMER"), writer("BOT"))

    async with world.sessions() as session:
        messages = await conversations.list_messages(session, world.thread_id)
        last_seq = (
            await session.execute(
                text("SELECT last_seq FROM cleo.threads WHERE id = :id"), {"id": world.thread_id}
            )
        ).scalar_one()
    assert [m.seq for m in messages] == list(range(1, 21))
    assert last_seq == 20


async def test_only_one_advisor_wins_a_simultaneous_take(world: World) -> None:
    ready = asyncio.Barrier(2)

    async def take(advisor_id: uuid.UUID) -> bool:
        async with world.sessions() as session:
            await session.execute(text("SELECT 1"))  # open the transaction first
            await ready.wait()
            won = await conversations.take_handoff(
                session, world.tenant_id, world.handoff_id, advisor_id
            )
            await asyncio.sleep(0.05)  # keep the row locked while the other one tries
            await session.commit()
            return won

    results = await asyncio.gather(*(take(advisor) for advisor in world.advisors))

    assert sorted(results) == [False, True]
    async with world.sessions() as session:
        owner = (
            await session.execute(
                text("SELECT advisor_id FROM cleo.handoffs WHERE id = :id"),
                {"id": world.handoff_id},
            )
        ).scalar_one()
    assert owner == world.advisors[results.index(True)]


async def test_a_thread_is_processed_one_turn_at_a_time(world: World) -> None:
    async with world.sessions() as first:
        await conversations.lock_thread(first, world.thread_id)

        async def second_turn() -> str:
            async with world.sessions() as second:
                state = await conversations.lock_thread(second, world.thread_id)
                assert state is not None
                return state.mode

        waiting = asyncio.create_task(second_turn())
        await asyncio.sleep(0.2)
        assert not waiting.done()

        await conversations.set_mode(first, world.thread_id, "ADVISOR")
        await first.commit()

    # The second turn reads the mode only after the first one finished.
    assert await asyncio.wait_for(waiting, timeout=5) == "ADVISOR"
