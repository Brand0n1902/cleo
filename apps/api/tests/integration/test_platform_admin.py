"""Users and companies of the platform API (skipped without TEST_DATABASE_URL). All rolled back."""

import os
import uuid
from collections.abc import AsyncIterator
from typing import Any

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


async def make_tenant(session: AsyncSession) -> uuid.UUID:
    tenant_id: uuid.UUID = (
        await session.execute(
            text(
                "INSERT INTO cleo.tenants (slug, name, assistant_name, timezone, business_days, "
                "opens_at, closes_at) VALUES (:s, 'Empresa Admin', 'Cléo', 'America/Lima', "
                "ARRAY['MON'], '09:00', '18:00') RETURNING id"
            ),
            {"s": f"admin-{uuid.uuid4().hex[:8]}"},
        )
    ).scalar_one()
    return tenant_id


async def make_user(
    session: AsyncSession, tenant_id: uuid.UUID | None, role: str
) -> tuple[uuid.UUID, str]:
    email = f"{uuid.uuid4().hex[:8]}@empresaadmin.example"
    user_id: uuid.UUID = (
        await session.execute(
            text(
                "INSERT INTO cleo.users (tenant_id, first_name, paternal_surname, document_type, "
                "document_number, email) VALUES (:t, 'Ana', 'Ríos', 'DNI', :d, :e) RETURNING id"
            ),
            {"t": tenant_id, "d": str(uuid.uuid4().int)[:8], "e": email},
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
    return user_id, email


async def login(client: httpx.AsyncClient, email: str, password: str = PASSWORD) -> int:
    response = await client.post(
        "/api/platform/auth/login", json={"email": email, "password": password}
    )
    return response.status_code


async def sign_in_as(
    client: httpx.AsyncClient, session: AsyncSession, tenant_id: uuid.UUID | None, role: str
) -> uuid.UUID:
    user_id, email = await make_user(session, tenant_id, role)
    assert await login(client, email) == 200
    return user_id


def new_user(**changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "first_name": "Lucía",
        "paternal_surname": "Torres",
        "maternal_surname": "Vega",
        "document_type": "DNI",
        "document_number": str(uuid.uuid4().int)[:8],
        "email": f"lucia-{uuid.uuid4().hex[:6]}@empresaadmin.example",
        "password": "contraseña-larga",
        "roles": ["ADVISOR"],
    }
    return body | changes


# --- Users -------------------------------------------------------------------------------------


async def test_admin_lists_only_active_users_of_their_company(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    other = await make_tenant(session)
    advisor_id, _ = await make_user(session, tenant_id, "ADVISOR")
    gone_id, _ = await make_user(session, tenant_id, "ADVISOR")
    foreign_id, _ = await make_user(session, other, "ADVISOR")
    await session.execute(
        text("UPDATE cleo.users SET deleted_at = now() WHERE id = :id"), {"id": gone_id}
    )
    admin_id = await sign_in_as(client, session, tenant_id, "ADMIN")

    users = (await client.get("/api/platform/users")).json()
    ids = {user["id"] for user in users}

    assert ids == {str(advisor_id), str(admin_id)}
    assert str(foreign_id) not in ids
    me = next(user for user in users if user["id"] == str(admin_id))
    assert me["roles"] == ["ADMIN"]
    assert me["last_login_at"] is not None
    assert me["full_name"] == "Ana Ríos"


async def test_supervisor_cannot_manage_users(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await sign_in_as(client, session, await make_tenant(session), "SUPERVISOR")

    assert (await client.get("/api/platform/users")).status_code == 403
    assert (await client.get("/api/platform/document-types")).status_code == 403


async def test_created_user_can_log_in(client: httpx.AsyncClient, session: AsyncSession) -> None:
    tenant_id = await make_tenant(session)
    await sign_in_as(client, session, tenant_id, "ADMIN")
    body = new_user(email=" Lucia.Nueva@EmpresaAdmin.example ", maternal_surname=None)

    response = await client.post("/api/platform/users", json=body)

    assert response.status_code == 201
    created = response.json()
    assert created["full_name"] == "Lucía Torres"
    assert created["email"] == "lucia.nueva@empresaadmin.example"
    assert created["roles"] == ["ADVISOR"]
    assert created["is_available"] is False
    stored = await session.scalar(
        text("SELECT password_hash FROM cleo.credentials WHERE user_id = :u"),
        {"u": created["id"]},
    )
    assert stored is not None and "contraseña" not in stored
    assert await login(client, "lucia.nueva@empresaadmin.example", "contraseña-larga") == 200


async def test_invalid_user_data_gets_spanish_messages(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await sign_in_as(client, session, await make_tenant(session), "ADMIN")

    short = await client.post("/api/platform/users", json=new_user(password="123456789"))
    unknown = await client.post(
        "/api/platform/users", json=new_user(document_type="LICENSE", document_number="AB1234")
    )

    assert short.status_code == unknown.status_code == 422
    assert short.json() == {"detail": "La contraseña debe tener al menos 10 caracteres."}
    assert unknown.json() == {"detail": "Elige un tipo de documento válido."}


async def test_repeated_email_and_document_get_409(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    await sign_in_as(client, session, tenant_id, "ADMIN")
    first = new_user()
    assert (await client.post("/api/platform/users", json=first)).status_code == 201

    same_email = await client.post("/api/platform/users", json=new_user(email=first["email"]))
    same_document = await client.post(
        "/api/platform/users", json=new_user(document_number=first["document_number"])
    )

    assert same_email.status_code == same_document.status_code == 409
    assert same_email.json() == {"detail": "Ya existe un usuario con ese correo."}
    assert same_document.json() == {
        "detail": "Ya existe un usuario de esta empresa con ese documento."
    }
    # The request session is still usable after the rejected inserts.
    assert (await client.get("/api/platform/users")).status_code == 200


async def test_email_of_a_deactivated_user_can_be_reused(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    await sign_in_as(client, session, tenant_id, "ADMIN")
    first = (await client.post("/api/platform/users", json=new_user())).json()
    assert (await client.delete(f"/api/platform/users/{first['id']}")).status_code == 204

    again = await client.post(
        "/api/platform/users",
        json=new_user(email=first["email"], document_number=first["document_number"]),
    )

    assert again.status_code == 201


async def test_admin_cannot_grant_owner_nor_reach_cleos_team(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    advisor_id, _ = await make_user(session, tenant_id, "ADVISOR")
    await sign_in_as(client, session, tenant_id, "ADMIN")
    edit = new_user(roles=["OWNER"])
    del edit["password"]

    created = await client.post("/api/platform/users", json=new_user(roles=["ADMIN", "OWNER"]))
    edited = await client.put(f"/api/platform/users/{advisor_id}", json=edit)
    team = await client.get("/api/platform/users", params={"team": "true"})

    assert created.status_code == edited.status_code == 422
    assert created.json() == {"detail": "El rol de owner es solo para el equipo de Cléo."}
    assert team.status_code == 403
    roles = await session.scalars(
        text("SELECT role_code FROM cleo.user_roles WHERE user_id = :u AND deleted_at IS NULL"),
        {"u": advisor_id},
    )
    assert list(roles) == ["ADVISOR"]


async def test_owner_adds_someone_to_cleos_team(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await sign_in_as(client, session, None, "OWNER")

    response = await client.post(
        "/api/platform/users", params={"team": "true"}, json=new_user(roles=[])
    )
    team = (await client.get("/api/platform/users", params={"team": "true"})).json()

    assert response.status_code == 201
    assert response.json()["roles"] == ["OWNER"]
    tenant = await session.scalar(
        text("SELECT tenant_id FROM cleo.users WHERE id = :u"), {"u": response.json()["id"]}
    )
    assert tenant is None
    assert response.json()["id"] in {user["id"] for user in team}


async def test_owner_creates_the_first_admin_of_a_company(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    await sign_in_as(client, session, None, "OWNER")

    response = await client.post(
        "/api/platform/users", params={"tenant_id": str(tenant_id)}, json=new_user(roles=["ADMIN"])
    )

    assert response.status_code == 201
    tenant = await session.scalar(
        text("SELECT tenant_id FROM cleo.users WHERE id = :u"), {"u": response.json()["id"]}
    )
    assert tenant == tenant_id


async def test_changing_roles_soft_deletes_and_regrants(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    advisor_id, _ = await make_user(session, tenant_id, "ADVISOR")
    await sign_in_as(client, session, tenant_id, "ADMIN")
    body = new_user(first_name="Diego", roles=["SUPERVISOR"])
    del body["password"]

    to_supervisor = await client.put(f"/api/platform/users/{advisor_id}", json=body)
    back = await client.put(
        f"/api/platform/users/{advisor_id}", json=body | {"roles": ["ADVISOR", "SUPERVISOR"]}
    )

    assert to_supervisor.json()["roles"] == ["SUPERVISOR"]
    assert to_supervisor.json()["full_name"] == "Diego Torres Vega"
    assert back.json()["roles"] == ["SUPERVISOR", "ADVISOR"]
    rows = (
        await session.execute(
            text("SELECT role_code FROM cleo.user_roles WHERE user_id = :u ORDER BY role_code"),
            {"u": advisor_id},
        )
    ).all()
    assert [row.role_code for row in rows] == ["ADVISOR", "SUPERVISOR"]  # one row per role


async def test_admin_cannot_touch_users_of_another_company(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    foreign_id, _ = await make_user(session, await make_tenant(session), "ADVISOR")
    await sign_in_as(client, session, await make_tenant(session), "ADMIN")
    body = new_user()
    del body["password"]

    edit = await client.put(f"/api/platform/users/{foreign_id}", json=body)
    password = await client.put(
        f"/api/platform/users/{foreign_id}/password", json={"password": "otra-clave-larga"}
    )
    delete = await client.delete(f"/api/platform/users/{foreign_id}")

    assert edit.status_code == password.status_code == delete.status_code == 404


async def test_nobody_changes_their_own_roles_nor_deactivates_themselves(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    admin_id = await sign_in_as(client, session, await make_tenant(session), "ADMIN")
    body = new_user(roles=["ADVISOR"])
    del body["password"]

    edit = await client.put(f"/api/platform/users/{admin_id}", json=body)
    delete = await client.delete(f"/api/platform/users/{admin_id}")

    assert edit.status_code == delete.status_code == 403
    assert edit.json() == {"detail": "No puedes cambiar tus propios roles."}
    assert delete.json() == {"detail": "No puedes desactivar tu propio usuario."}


async def test_new_password_replaces_the_old_one(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    advisor_id, advisor_email = await make_user(session, tenant_id, "ADVISOR")
    await sign_in_as(client, session, tenant_id, "ADMIN")

    response = await client.put(
        f"/api/platform/users/{advisor_id}/password", json={"password": "nueva-clave-larga"}
    )

    assert response.status_code == 204
    assert await login(client, advisor_email, "nueva-clave-larga") == 200
    assert await login(client, advisor_email, PASSWORD) == 401


async def test_deactivated_user_loses_access_credential_and_roles(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    advisor_id, advisor_email = await make_user(session, tenant_id, "ADVISOR")
    await sign_in_as(client, session, tenant_id, "ADMIN")

    assert (await client.delete(f"/api/platform/users/{advisor_id}")).status_code == 204

    assert await login(client, advisor_email) == 401
    row = (
        await session.execute(
            text(
                "SELECT u.deleted_at IS NOT NULL AS user_gone, "
                "c.deleted_at IS NOT NULL AS credential_gone, "
                "r.deleted_at IS NOT NULL AS role_gone FROM cleo.users u "
                "JOIN cleo.credentials c ON c.user_id = u.id "
                "JOIN cleo.user_roles r ON r.user_id = u.id WHERE u.id = :u"
            ),
            {"u": advisor_id},
        )
    ).one()
    assert row.user_gone and row.credential_gone and row.role_gone


async def test_document_types_catalog(client: httpx.AsyncClient, session: AsyncSession) -> None:
    await sign_in_as(client, session, await make_tenant(session), "ADMIN")

    codes = {t["code"] for t in (await client.get("/api/platform/document-types")).json()}

    assert codes == {"DNI", "FOREIGN_ID", "RUC", "PASSPORT"}


# --- Companies ---------------------------------------------------------------------------------


async def test_only_the_owner_manages_companies(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await sign_in_as(client, session, await make_tenant(session), "ADMIN")

    assert (await client.get("/api/platform/companies")).status_code == 403
    assert (await client.post("/api/platform/companies", json={"name": "X"})).status_code == 403


async def test_company_is_created_with_defaults(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await sign_in_as(client, session, None, "OWNER")
    suffix = uuid.uuid4().hex[:6]

    response = await client.post(
        "/api/platform/companies", json={"name": f"Recuperos Andinos S.A.C. {suffix}"}
    )

    assert response.status_code == 201
    company = response.json()
    assert company["slug"] == f"recuperos-andinos-s-a-c-{suffix}"
    assert (company["assistant_name"], company["timezone"]) == ("Cléo", "America/Lima")
    assert company["user_count"] == 0
    hours = (
        await session.execute(
            text("SELECT business_days, opens_at, closes_at FROM cleo.tenants WHERE id = :t"),
            {"t": company["id"]},
        )
    ).one()
    assert hours.business_days == ["MON", "TUE", "WED", "THU", "FRI"]
    assert (str(hours.opens_at), str(hours.closes_at)) == ("09:00:00", "18:00:00")
    options = (await client.get("/api/platform/tenants/options")).json()
    assert company["id"] in {option["id"] for option in options}


async def test_invalid_company_data(client: httpx.AsyncClient, session: AsyncSession) -> None:
    await sign_in_as(client, session, None, "OWNER")
    slug = f"empresa-{uuid.uuid4().hex[:6]}"
    await client.post("/api/platform/companies", json={"name": "Una", "slug": slug})

    repeated = await client.post("/api/platform/companies", json={"name": "Otra", "slug": slug})
    spaces = await client.post("/api/platform/companies", json={"name": "X", "slug": "mi empresa"})
    timezone = await client.post(
        "/api/platform/companies", json={"name": "Y", "timezone": "Lima/Peru"}
    )

    assert repeated.status_code == 409
    assert repeated.json() == {"detail": "Ya existe una empresa con esa dirección."}
    assert spaces.status_code == timezone.status_code == 422


async def test_owner_edits_basic_data(client: httpx.AsyncClient, session: AsyncSession) -> None:
    tenant_id = await make_tenant(session)
    await make_user(session, tenant_id, "ADVISOR")
    await sign_in_as(client, session, None, "OWNER")
    slug = f"nuevo-{uuid.uuid4().hex[:6]}"

    response = await client.put(
        f"/api/platform/companies/{tenant_id}",
        json={"name": "Nombre Nuevo", "slug": slug, "description": "Cartera castigada"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Nombre Nuevo"
    assert response.json()["slug"] == slug
    assert response.json()["user_count"] == 1


async def test_deactivated_company_disappears_and_its_users_cannot_log_in(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    _, admin_email = await make_user(session, tenant_id, "ADMIN")
    await sign_in_as(client, session, None, "OWNER")

    assert (await client.delete(f"/api/platform/companies/{tenant_id}")).status_code == 204

    listed = {c["id"] for c in (await client.get("/api/platform/companies")).json()}
    assert str(tenant_id) not in listed
    assert await login(client, admin_email) == 401
