"""Dashboard metrics of the platform API (skipped without TEST_DATABASE_URL). All rolled back."""

import os
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from cleo.api.app import create_app
from cleo.api.deps import get_session
from cleo.application.accounts import hash_password

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL is not set")
PASSWORD = "clave-de-prueba-123"


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    assert TEST_DATABASE_URL is not None
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        yield AsyncSession(
            bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        await transaction.rollback()
    await engine.dispose()


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    app: FastAPI = create_app()

    async def same_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = same_session
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        yield http


async def make_tenant(session: AsyncSession, timezone: str = "America/Lima") -> uuid.UUID:
    tenant_id: uuid.UUID = (
        await session.execute(
            text(
                "INSERT INTO cleo.tenants (slug, name, assistant_name, timezone, business_days, "
                "opens_at, closes_at) VALUES (:s, 'Empresa Dashboard', 'Cléo', :tz, "
                "ARRAY['MON'], '09:00', '18:00') RETURNING id"
            ),
            {"s": f"dash-{uuid.uuid4().hex[:8]}", "tz": timezone},
        )
    ).scalar_one()
    return tenant_id


async def sign_in(
    client: httpx.AsyncClient, session: AsyncSession, tenant_id: uuid.UUID | None, role: str
) -> None:
    email = f"{uuid.uuid4().hex[:8]}@empresadash.example"
    user_id = (
        await session.execute(
            text(
                "INSERT INTO cleo.users (tenant_id, first_name, paternal_surname, document_type, "
                "document_number, email) VALUES (:t, 'Ana', 'Ríos', 'DNI', :d, :e) RETURNING id"
            ),
            {"t": tenant_id, "d": uuid.uuid4().hex[:8], "e": email},
        )
    ).scalar_one()
    await session.execute(
        text("INSERT INTO cleo.credentials (user_id, password_hash) VALUES (:u, :h)"),
        {"u": user_id, "h": hash_password(PASSWORD)},
    )
    await session.execute(
        text("INSERT INTO cleo.user_roles (user_id, role_code) VALUES (:u, :r)"),
        {"u": user_id, "r": role},
    )
    response = await client.post(
        "/api/platform/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 200


async def make_thread(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    created_at: datetime,
    handoffs: int = 0,
    deleted: bool = False,
    handoff_deleted: bool = False,
) -> None:
    thread_id = (
        await session.execute(
            text(
                "INSERT INTO cleo.threads (tenant_id, created_at, deleted_at) "
                "VALUES (:t, :c, CASE WHEN :d THEN now() END) RETURNING id"
            ),
            {"t": tenant_id, "c": created_at, "d": deleted},
        )
    ).scalar_one()
    for _ in range(handoffs):
        await session.execute(
            text(
                "INSERT INTO cleo.handoffs (tenant_id, thread_id, kind, reason, deleted_at) "
                "VALUES (:t, :th, 'LIVE', 'pide una persona', CASE WHEN :d THEN now() END)"
            ),
            {"t": tenant_id, "th": thread_id, "d": handoff_deleted},
        )


def this_month_utc() -> datetime:
    """Noon UTC on the 15th of the current month: inside the month in any American timezone."""
    now = datetime.now(UTC)
    return now.replace(day=15, hour=12, minute=0, second=0, microsecond=0)


async def test_months_without_conversations_are_zero(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    for _ in range(3):
        await make_thread(session, tenant_id, this_month_utc())
    await sign_in(client, session, tenant_id, "ADMIN")

    body = (await client.get("/api/platform/dashboard")).json()

    assert body["timezone"] == "America/Lima"
    assert len(body["months"]) == 6
    assert [m["conversations"] for m in body["months"]] == [0, 0, 0, 0, 0, 3]
    assert body["months"][-1]["month"] == this_month_utc().strftime("%Y-%m")


async def test_a_thread_counts_in_the_companys_month(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    month_start = this_month_utc().replace(day=1, hour=2)  # still last month in Lima (UTC-5)
    await make_thread(session, tenant_id, month_start)
    await sign_in(client, session, tenant_id, "SUPERVISOR")

    months = (await client.get("/api/platform/dashboard", params={"months": 2})).json()["months"]

    assert [m["conversations"] for m in months] == [1, 0]


async def test_escalated_once_per_thread_and_only_live_rows(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    other = await make_tenant(session)
    now = this_month_utc()
    await make_thread(session, tenant_id, now, handoffs=2)
    await make_thread(session, tenant_id, now)
    await make_thread(session, tenant_id, now, handoffs=1, handoff_deleted=True)
    await make_thread(session, tenant_id, now, handoffs=1, deleted=True)
    await make_thread(session, other, now, handoffs=1)
    await make_thread(session, tenant_id, now - timedelta(days=40), handoffs=1)
    await sign_in(client, session, tenant_id, "ADMIN")

    months = (await client.get("/api/platform/dashboard")).json()["months"]

    assert months[-1] == {
        "month": now.strftime("%Y-%m"),
        "conversations": 3,
        "escalated": 1,
        "resolved_by_cleo": 2,
    }
    assert months[-2]["escalated"] == 1


async def test_owner_sees_the_chosen_company(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    await make_thread(session, tenant_id, this_month_utc())
    await sign_in(client, session, None, "OWNER")

    missing = await client.get("/api/platform/dashboard")
    chosen = await client.get("/api/platform/dashboard", params={"tenant_id": str(tenant_id)})

    assert missing.status_code == 400
    assert chosen.json()["months"][-1]["conversations"] == 1


async def test_advisor_gets_403_and_months_out_of_range_422(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    await sign_in(client, session, tenant_id, "ADVISOR")
    assert (await client.get("/api/platform/dashboard")).status_code == 403

    await sign_in(client, session, tenant_id, "ADMIN")
    assert (await client.get("/api/platform/dashboard", params={"months": 30})).status_code == 422
