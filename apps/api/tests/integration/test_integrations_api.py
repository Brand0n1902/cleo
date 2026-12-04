"""«Integraciones» API, the connector it feeds and the demo seed (skipped without a database)."""

import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from cleo.application.integrations import PRIVATE_RULE
from cleo.infrastructure.company import build_company_client
from cleo.infrastructure.seed import seed_tenant_apis
from cleo.infrastructure.settings import get_settings
from cleo.infrastructure.tenants import get_tenant_by_id
from tests.integration import test_platform_auth as auth
from tests.integration.test_platform_auth import (
    TEST_DATABASE_URL,
    login,
    make_tenant,
    make_user,
)

pytestmark = auth.pytestmark
session = auth.session
client = auth.client

URL = "/api/platform/integrations"
SECRET = "clave-super-secreta-123"


def api(tool: str = "get_debts", **changes: Any) -> dict[str, Any]:
    paths = {
        "get_debts": "/customers/{customer_ref}/debts",
        "get_cna_status": "/customers/{customer_ref}/cna",
        "get_campaigns": "/customers/{customer_ref}/debts/{debt_id}/campaigns",
    }
    item: dict[str, Any] = {
        "tool": tool,
        "visibility": "PRIVATE",
        "url": "https://api.empresa.example" + paths[tool],
        "auth": {"type": "api_key", "header": "X-Api-Key", "secret": SECRET},
    }
    return item | changes


async def signed_in_admin(client: httpx.AsyncClient, session: AsyncSession) -> uuid.UUID:
    tenant_id = await make_tenant(session)
    _, email = await make_user(session, tenant_id, "ADMIN")
    await login(client, email)
    return tenant_id


def configured(listing: httpx.Response) -> dict[str, dict[str, Any]]:
    return {item["tool"]: item["api"] for item in listing.json() if item["api"]}


async def test_advisor_cannot_see_integrations(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    _, email = await make_user(session, await make_tenant(session), "ADVISOR")
    await login(client, email)

    assert (await client.get(URL)).status_code == 403


async def test_upload_lists_the_five_tools_without_secrets(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await signed_in_admin(client, session)

    saved = await client.post(f"{URL}/upload", json={"apis": [api(), api("get_cna_status")]})
    listing = await client.get(URL)

    assert saved.json() == {"saved": ["get_debts", "get_cna_status"]}
    assert [item["tool"] for item in listing.json()] == [
        "get_debts",
        "get_campaigns",
        "quote_agreement",
        "register_agreement",
        "get_cna_status",
    ]
    debts = configured(listing)["get_debts"]
    assert debts["has_secret"] is True
    assert debts["visibility"] == "PRIVATE"
    assert debts["timeout_seconds"] == 5
    assert SECRET not in listing.text
    assert "secret_ciphertext" not in listing.text
    stored = await session.execute(
        text(
            "SELECT definition::text, secret_ciphertext FROM cleo.tenant_apis WHERE tenant_id = :t"
        ),
        {"t": tenant_id},
    )
    for definition, ciphertext in stored:
        assert SECRET not in definition
        assert SECRET.encode() not in ciphertext


async def test_upload_with_errors_saves_nothing(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Production rule (http rejected), whatever the developer's .env allows.
    monkeypatch.setattr(get_settings(), "company_api_allow_http", False)
    await signed_in_admin(client, session)
    bad = api("get_cna_status", url="http://api.empresa.example/customers/{customer_ref}/cna")

    response = await client.post(
        f"{URL}/upload",
        json={"apis": [api(), bad, api("get_campaigns", visibility="PUBLIC")]},
    )

    assert response.status_code == 422
    body = response.json()
    assert body["detail"].startswith("No se guardó nada: 2 APIs con errores.")
    assert [(e["index"], e["tool"]) for e in body["errors"]] == [
        (1, "get_cna_status"),
        (2, "get_campaigns"),
    ]
    assert PRIVATE_RULE in body["errors"][1]["messages"]
    assert configured(await client.get(URL)) == {}


async def test_unreadable_upload_gets_a_message(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await signed_in_admin(client, session)

    response = await client.post(f"{URL}/upload", json=[api()])

    assert response.status_code == 422
    assert response.json() == {"detail": 'El JSON debe ser un objeto con la lista "apis".'}


async def test_replacing_a_tool_keeps_one_row_the_secret_and_other_tools(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await signed_in_admin(client, session)
    await client.post(f"{URL}/upload", json={"apis": [api(), api("get_cna_status")]})
    await client.patch(f"{URL}/get_debts", json={"is_enabled": False})
    new_url = "https://otra.empresa.example/clientes/{customer_ref}/deudas"

    response = await client.post(
        f"{URL}/upload",
        json={"apis": [api(url=new_url, timeout_seconds=8, auth={"type": "api_key"})]},
    )

    assert response.status_code == 200
    apis = configured(await client.get(URL))
    assert apis["get_debts"]["url"] == new_url
    assert apis["get_debts"]["timeout_seconds"] == 8
    assert apis["get_debts"]["is_enabled"] is False  # Replacing keeps the switch.
    assert apis["get_debts"]["has_secret"] is True
    assert "get_cna_status" in apis
    rows = await session.execute(
        text(
            "SELECT count(*) FROM cleo.tenant_apis "
            "WHERE tenant_id = :t AND tool = 'get_debts' AND deleted_at IS NULL"
        ),
        {"t": tenant_id},
    )
    assert rows.scalar_one() == 1


async def test_connector_uses_only_enabled_apis_with_the_decrypted_secret(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await signed_in_admin(client, session)
    await client.post(
        f"{URL}/upload",
        json={
            "apis": [
                api(auth={"type": "bearer", "secret": SECRET}),
                api("get_cna_status"),
                api("get_campaigns"),
            ]
        },
    )
    await client.patch(f"{URL}/get_cna_status", json={"is_enabled": False})
    await client.delete(f"{URL}/get_campaigns")
    tenant = await get_tenant_by_id(session, tenant_id)
    assert tenant is not None

    company = await build_company_client(session, tenant)

    assert company.available_tools == {"get_debts"}
    endpoint = company._endpoints["get_debts"]
    assert endpoint.headers == {"Authorization": f"Bearer {SECRET}"}
    assert endpoint.render({"customer_ref": "c-1"}).endswith("/customers/c-1/debts")


async def test_delete_is_logical_and_the_tool_can_be_uploaded_again(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await signed_in_admin(client, session)
    await client.post(f"{URL}/upload", json={"apis": [api()]})

    deleted = await client.delete(f"{URL}/get_debts")
    again = await client.delete(f"{URL}/get_debts")
    missing_secret = await client.post(
        f"{URL}/upload", json={"apis": [api(auth={"type": "api_key"})]}
    )
    reuploaded = await client.post(f"{URL}/upload", json={"apis": [api()]})

    assert deleted.status_code == 204
    assert again.status_code == 404
    assert missing_secret.status_code == 422  # The deleted row's secret is not reused.
    assert reuploaded.status_code == 200
    counts = await session.execute(
        text(
            "SELECT count(*) FILTER (WHERE deleted_at IS NULL), count(*) "
            "FROM cleo.tenant_apis WHERE tenant_id = :t"
        ),
        {"t": tenant_id},
    )
    assert tuple(counts.one()) == (1, 2)


async def test_template_is_downloadable(client: httpx.AsyncClient, session: AsyncSession) -> None:
    await signed_in_admin(client, session)

    response = await client.get(f"{URL}/template")

    assert len(response.json()["apis"]) == 5


async def test_seed_creates_the_demo_apis_once() -> None:
    assert TEST_DATABASE_URL is not None
    engine = create_async_engine(TEST_DATABASE_URL)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    slug = f"seed-apis-{uuid.uuid4().hex[:8]}"
    try:
        async with sessions.begin() as s:
            await s.execute(
                text(
                    "INSERT INTO cleo.tenants (slug, name, assistant_name, timezone, "
                    "business_days, opens_at, closes_at) VALUES (:s, 'Semilla', 'Cléo', "
                    "'America/Lima', ARRAY['MON'], '09:00', '18:00')"
                ),
                {"s": slug},
            )

        first = await seed_tenant_apis(sessions, slug, "http://demo-api:8100/", "demo-key")
        second = await seed_tenant_apis(sessions, slug, "http://demo-api:8100", "demo-key")

        assert len(first) == 5
        assert second == []
        async with sessions() as s:
            tenant_id = await s.scalar(
                text("SELECT id FROM cleo.tenants WHERE slug = :s"), {"s": slug}
            )
            tenant = await get_tenant_by_id(s, tenant_id)
            assert tenant is not None
            company = await build_company_client(s, tenant)
            assert len(company.available_tools) == 5
            debts = company._endpoints["get_debts"]
            assert debts.url == "http://demo-api:8100/customers/{customer_ref}/debts"
            assert debts.headers == {"X-Api-Key": "demo-key"}
    finally:
        async with sessions.begin() as s:
            ids = "(SELECT id FROM cleo.tenants WHERE slug = :s)"
            await s.execute(
                text(f"DELETE FROM cleo.tenant_apis WHERE tenant_id IN {ids}"), {"s": slug}
            )
            await s.execute(text("DELETE FROM cleo.tenants WHERE slug = :s"), {"s": slug})
        await engine.dispose()
