"""Login, session and permissions of the platform API (skipped without TEST_DATABASE_URL).

Requests go through the real app in the test's event loop; all database work is rolled back.
"""

import os
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi import APIRouter, Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from cleo.api.app import create_app
from cleo.api.deps import SESSION_COOKIE, TenantScope, get_session, require_roles
from cleo.application.accounts import hash_password, issue_session_token
from cleo.infrastructure.settings import get_settings

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL is not set")
PASSWORD = "clave-de-prueba-123"
probe = APIRouter()


@probe.get("/admin-only", dependencies=[Depends(require_roles("ADMIN"))])
async def admin_only() -> dict[str, bool]:
    return {"ok": True}


@probe.get("/scoped")
async def scoped(tenant_id: TenantScope) -> dict[str, str]:
    return {"tenant_id": str(tenant_id)}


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
    app.include_router(probe, prefix="/api/platform/probe")

    async def same_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = same_session
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        yield http


async def make_tenant(session: AsyncSession) -> uuid.UUID:
    tenant_id: uuid.UUID = (
        await session.execute(
            text(
                "INSERT INTO cleo.tenants (slug, name, assistant_name, timezone, business_days, "
                "opens_at, closes_at) VALUES (:s, 'Empresa Auth', 'Cléo', 'America/Lima', "
                "ARRAY['MON'], '09:00', '18:00') RETURNING id"
            ),
            {"s": f"auth-{uuid.uuid4().hex[:8]}"},
        )
    ).scalar_one()
    return tenant_id


async def make_user(
    session: AsyncSession, tenant_id: uuid.UUID | None, *roles: str
) -> tuple[uuid.UUID, str]:
    email = f"{uuid.uuid4().hex[:8]}@empresaauth.example"
    user_id: uuid.UUID = (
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
    for role in roles:
        await session.execute(
            text("INSERT INTO cleo.user_roles (user_id, role_code) VALUES (:u, :r)"),
            {"u": user_id, "r": role},
        )
    return user_id, email


async def login(client: httpx.AsyncClient, email: str, password: str = PASSWORD) -> httpx.Response:
    return await client.post(
        "/api/platform/auth/login", json={"email": email, "password": password}
    )


async def test_login_returns_the_user_and_sets_an_http_only_cookie(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    _, email = await make_user(session, tenant_id, "ADVISOR")

    response = await login(client, email)

    assert response.status_code == 200
    body = response.json()
    assert body["full_name"] == "Ana Ríos"
    assert body["tenant"]["name"] == "Empresa Auth"
    assert body["roles"] == ["ADVISOR"]
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "samesite=lax" in cookie.lower()
    assert (await client.get("/api/platform/auth/me")).json()["email"] == email


async def test_wrong_password_and_unknown_email_get_the_same_error(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    _, email = await make_user(session, await make_tenant(session), "ADVISOR")

    wrong = await login(client, email, "otra-clave")
    unknown = await login(client, "nadie@empresaauth.example")

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "Correo o contraseña incorrectos."}
    assert "set-cookie" not in wrong.headers


async def test_deleted_user_cannot_log_in(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user_id, email = await make_user(session, await make_tenant(session), "ADVISOR")
    await session.execute(
        text("UPDATE cleo.users SET deleted_at = now() WHERE id = :id"), {"id": user_id}
    )

    assert (await login(client, email)).json() == {"detail": "Correo o contraseña incorrectos."}


async def test_expired_or_altered_cookie_is_rejected(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id, _ = await make_user(session, await make_tenant(session), "ADVISOR")
    secret = get_settings().session_secret
    expired = issue_session_token(user_id, secret, now=datetime.now(UTC) - timedelta(hours=13))
    altered = issue_session_token(user_id, secret)[:-2] + "xx"

    for token in (expired, altered):
        client.cookies.set(SESSION_COOKIE, token)
        assert (await client.get("/api/platform/auth/me")).status_code == 401


async def test_user_deleted_with_an_open_session_is_rejected(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id, email = await make_user(session, await make_tenant(session), "ADVISOR")
    await login(client, email)
    await session.execute(
        text("UPDATE cleo.users SET deleted_at = now() WHERE id = :id"), {"id": user_id}
    )

    assert (await client.get("/api/platform/auth/me")).status_code == 401


async def test_logout_ends_the_session(client: httpx.AsyncClient, session: AsyncSession) -> None:
    _, email = await make_user(session, await make_tenant(session), "ADVISOR")
    await login(client, email)

    assert (await client.post("/api/platform/auth/logout")).status_code == 204
    assert (await client.get("/api/platform/auth/me")).status_code == 401


async def test_role_without_permission_gets_403(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    _, email = await make_user(session, await make_tenant(session), "ADVISOR")
    await login(client, email)

    assert (await client.get("/api/platform/probe/admin-only")).status_code == 403


async def test_company_user_always_works_on_their_company(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    other = await make_tenant(session)
    _, email = await make_user(session, tenant_id, "ADMIN")
    await login(client, email)

    own = await client.get("/api/platform/probe/scoped")
    foreign = await client.get("/api/platform/probe/scoped", params={"tenant_id": str(other)})

    assert own.json() == {"tenant_id": str(tenant_id)}
    assert foreign.status_code == 403


async def test_owner_must_choose_a_company(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    _, email = await make_user(session, None, "OWNER")
    await login(client, email)

    missing = await client.get("/api/platform/probe/scoped")
    chosen = await client.get("/api/platform/probe/scoped", params={"tenant_id": str(tenant_id)})
    options = await client.get("/api/platform/tenants/options")

    assert missing.status_code == 400
    assert missing.json() == {"detail": "Elige una empresa."}
    assert chosen.json() == {"tenant_id": str(tenant_id)}
    assert str(tenant_id) in {option["id"] for option in options.json()}


async def test_tenant_options_are_only_for_the_owner(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    _, email = await make_user(session, await make_tenant(session), "ADMIN")
    await login(client, email)

    assert (await client.get("/api/platform/tenants/options")).status_code == 403
