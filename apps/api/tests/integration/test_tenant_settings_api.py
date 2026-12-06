"""«Mi empresa» API (skipped without TEST_DATABASE_URL). All database work is rolled back."""

import uuid

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from cleo.infrastructure.tenants import get_faq, get_tenant_by_id
from tests.integration import test_platform_auth as auth
from tests.integration.test_platform_auth import login, make_tenant, make_user

# Same rolled-back session and app client as the platform auth tests.
pytestmark = auth.pytestmark
session = auth.session
client = auth.client

PROFILE = {
    "name": "Empresa Ajustes",
    "description": "Cartera castigada",
    "assistant_name": "Lía",
    "chat_color": "#1E40AF",
    "timezone": "America/Lima",
    "business_hours": [
        *(
            {"day": d, "opens": "09:00", "closes": "18:30"}
            for d in ("MON", "TUE", "WED", "THU", "FRI")
        ),
        {"day": "SAT", "opens": "09:00", "closes": "13:00"},
    ],
    "phone": "01 555 0101",
    "whatsapp": "900 000 101",
    "email": "hola@ajustes.example",
    "judicial_contact": "01 555 0101, opción 3",
}


async def signed_in_admin(client: httpx.AsyncClient, session: AsyncSession) -> uuid.UUID:
    tenant_id = await make_tenant(session)
    _, email = await make_user(session, tenant_id, "ADMIN")
    await login(client, email)
    return tenant_id


async def test_other_roles_cannot_read_the_settings(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    for role in ("ADVISOR", "SUPERVISOR"):
        _, email = await make_user(session, tenant_id, role)
        await login(client, email)
        assert (await client.get("/api/platform/company")).status_code == 403


async def test_owner_works_on_the_chosen_company(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await make_tenant(session)
    _, email = await make_user(session, None, "OWNER")
    await login(client, email)

    response = await client.get("/api/platform/company", params={"tenant_id": str(tenant_id)})

    assert response.status_code == 200
    assert response.json()["name"] == "Empresa Auth"


async def test_saved_profile_is_what_cleo_reads(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await signed_in_admin(client, session)

    response = await client.put("/api/platform/company", json=PROFILE)

    assert response.status_code == 200
    assert response.json()["assistant_name"] == "Lía"
    saved = response.json()["business_hours"]
    assert [h["day"] for h in saved] == ["MON", "TUE", "WED", "THU", "FRI", "SAT"]
    assert saved[-1] == {"day": "SAT", "opens": "09:00:00", "closes": "13:00:00"}
    tenant = await get_tenant_by_id(session, tenant_id)
    assert tenant is not None
    assert tenant.assistant_name == "Lía"
    assert tenant.chat_color == "#1E40AF"
    saturday = tenant.support.business_hours.days[-1]
    assert (saturday.day, str(saturday.opens), str(saturday.closes)) == (
        "SAT",
        "09:00:00",
        "13:00:00",
    )


async def test_invalid_profile_gets_a_spanish_message_and_nothing_changes(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await signed_in_admin(client, session)

    saturday_inverted = {"day": "SAT", "opens": "18:00", "closes": "09:00"}
    inverted = await client.put(
        "/api/platform/company", json=PROFILE | {"business_hours": [saturday_inverted]}
    )
    pale = await client.put("/api/platform/company", json=PROFILE | {"chat_color": "#38BDF8"})

    assert inverted.status_code == pale.status_code == 422
    assert inverted.json() == {
        "detail": "El sábado, la hora de apertura debe ser anterior a la de cierre."
    }
    assert "no se leería bien" in pale.json()["detail"]
    tenant = await get_tenant_by_id(session, tenant_id)
    assert tenant is not None
    assert tenant.chat_color == "#1D4ED8"


async def test_faq_add_edit_delete_and_what_cleo_reads(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await signed_in_admin(client, session)
    url = "/api/platform/company/faq"

    first = (await client.post(url, json={"question": "¿Uno?", "answer": "Sí"})).json()
    second = await client.post(url, json={"question": "¿Dos?", "answer": "Tal vez"})
    edited = await client.put(f"{url}/{first['id']}", json={"question": "¿Uno?", "answer": "No"})
    empty = await client.post(url, json={"question": "¿Tres?", "answer": " "})
    deleted = await client.delete(f"{url}/{second.json()['id']}")

    assert second.status_code == 201
    assert second.json()["position"] == first["position"] + 1
    assert edited.json()["answer"] == "No"
    assert empty.status_code == 422
    assert deleted.status_code == 204
    assert [(e.question, e.answer) for e in await get_faq(session, tenant_id)] == [("¿Uno?", "No")]
    assert [item["question"] for item in (await client.get(url)).json()] == ["¿Uno?"]
    row = await session.execute(
        text("SELECT deleted_at FROM cleo.faq_entries WHERE id = :id"),
        {"id": second.json()["id"]},
    )
    assert row.scalar_one() is not None


async def test_deleted_or_foreign_items_cannot_be_edited(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    other = await make_tenant(session)
    foreign_id = (
        await session.execute(
            text(
                "INSERT INTO cleo.faq_entries (tenant_id, question, answer, position) "
                "VALUES (:t, '¿Ajena?', 'Sí', 1) RETURNING id"
            ),
            {"t": other},
        )
    ).scalar_one()
    await signed_in_admin(client, session)
    url = "/api/platform/company/faq"
    own = (await client.post(url, json={"question": "¿Mía?", "answer": "Sí"})).json()
    await client.delete(f"{url}/{own['id']}")

    for item_id in (foreign_id, own["id"]):
        response = await client.put(f"{url}/{item_id}", json={"question": "x", "answer": "y"})
        assert response.status_code == 404
        assert (await client.delete(f"{url}/{item_id}")).status_code == 404


async def test_reorder_payment_methods_is_what_cleo_reads(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    tenant_id = await signed_in_admin(client, session)
    url = "/api/platform/company/payment-methods"
    ids = [
        (await client.post(url, json={"name": name, "instructions": "En agencias"})).json()["id"]
        for name in ("Banco A", "Banco B", "Banco C")
    ]

    response = await client.put(f"{url}/order", json={"ids": [ids[2], ids[0], ids[1]]})

    assert [m["name"] for m in response.json()] == ["Banco C", "Banco A", "Banco B"]
    tenant = await get_tenant_by_id(session, tenant_id)
    assert tenant is not None
    assert [m.name for m in tenant.payment_methods] == ["Banco C", "Banco A", "Banco B"]


async def test_stale_order_is_rejected(client: httpx.AsyncClient, session: AsyncSession) -> None:
    await signed_in_admin(client, session)
    url = "/api/platform/company/faq"
    seen = (await client.post(url, json={"question": "¿Uno?", "answer": "Sí"})).json()["id"]
    await client.post(url, json={"question": "¿Nueva?", "answer": "Sí"})

    response = await client.put(f"{url}/order", json={"ids": [seen]})

    assert response.status_code == 409
    assert response.json() == {
        "detail": "La lista cambió mientras la editabas. Recarga e inténtalo de nuevo."
    }
