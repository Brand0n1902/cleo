"""Rules of the platform schema, checked against a migrated Postgres (skipped without one).

Each test runs inside a transaction that is rolled back, so the database stays clean.
"""

import os
import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture
async def db() -> AsyncIterator[AsyncConnection]:
    assert TEST_DATABASE_URL is not None
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        yield connection
        await transaction.rollback()
    await engine.dispose()


async def scalar(db: AsyncConnection, sql: str, **params: Any) -> Any:
    return (await db.execute(text(sql), params)).scalar_one()


async def rejects(db: AsyncConnection, sql: str, **params: Any) -> bool:
    """True if the database refuses the statement; the outer transaction stays usable."""
    savepoint = await db.begin_nested()
    try:
        await db.execute(text(sql), params)
    except IntegrityError:
        await savepoint.rollback()
        return True
    await savepoint.rollback()
    return False


async def new_tenant(db: AsyncConnection) -> uuid.UUID:
    tenant_id: uuid.UUID = await scalar(
        db,
        """
        INSERT INTO cleo.tenants (slug, name, assistant_name, timezone, business_days,
                                  opens_at, closes_at)
        VALUES (:slug, 'Empresa Test', 'Cléo', 'America/Lima', ARRAY['MON'], '09:00', '18:00')
        RETURNING id
        """,
        slug=f"test-{uuid.uuid4().hex[:8]}",
    )
    return tenant_id


INSERT_USER = """
    INSERT INTO cleo.users (tenant_id, first_name, paternal_surname, maternal_surname,
                            document_type, document_number, email)
    VALUES (:tenant_id, :first, :paternal, :maternal, :doc_type, :doc, :email)
    RETURNING id
"""


def user_params(tenant_id: uuid.UUID | None, **overrides: Any) -> dict[str, Any]:
    params: dict[str, Any] = {
        "tenant_id": tenant_id,
        "first": "Ana",
        "paternal": "Ríos",
        "maternal": "Vega",
        "doc_type": "DNI",
        "doc": uuid.uuid4().hex[:8],
        "email": f"{uuid.uuid4().hex[:8]}@empresatest.example",
    }
    params.update(overrides)
    return params


async def test_new_row_gets_audit_dates(db: AsyncConnection) -> None:
    tenant_id = await new_tenant(db)

    row = (
        await db.execute(
            text("SELECT created_at, modified_at, deleted_at FROM cleo.tenants WHERE id = :id"),
            {"id": tenant_id},
        )
    ).one()

    assert row.created_at is not None
    assert row.modified_at == row.created_at
    assert row.deleted_at is None


async def test_hand_written_update_refreshes_modified_at(db: AsyncConnection) -> None:
    tenant_id = await new_tenant(db)
    old = "2000-01-01T00:00:00+00:00"
    # Backdate the row; the trigger is paused only while modified_at is backdated.
    await db.execute(
        text("UPDATE cleo.tenants SET created_at = :old WHERE id = :id"),
        {"old": old, "id": tenant_id},
    )
    await db.execute(text("ALTER TABLE cleo.tenants DISABLE TRIGGER tenants_touch_modified_at"))
    await db.execute(
        text("UPDATE cleo.tenants SET modified_at = :old WHERE id = :id"),
        {"old": old, "id": tenant_id},
    )
    await db.execute(text("ALTER TABLE cleo.tenants ENABLE TRIGGER tenants_touch_modified_at"))

    await db.execute(
        text("UPDATE cleo.tenants SET name = 'Otra' WHERE id = :id"), {"id": tenant_id}
    )

    row = (
        await db.execute(
            text("SELECT created_at, modified_at FROM cleo.tenants WHERE id = :id"),
            {"id": tenant_id},
        )
    ).one()
    assert row.created_at.year == 2000
    assert row.modified_at.year > 2000


async def test_email_is_reusable_after_soft_delete(db: AsyncConnection) -> None:
    tenant_id = await new_tenant(db)
    email = "ana@empresatest.example"
    first = await scalar(db, INSERT_USER, **user_params(tenant_id, email=email))
    await db.execute(text("UPDATE cleo.users SET deleted_at = now() WHERE id = :id"), {"id": first})

    await scalar(db, INSERT_USER, **user_params(tenant_id, email=email))

    active = await scalar(
        db, "SELECT count(*) FROM cleo.users WHERE email = :e AND deleted_at IS NULL", e=email
    )
    total = await scalar(db, "SELECT count(*) FROM cleo.users WHERE email = :e", e=email)
    assert (active, total) == (1, 2)


async def test_duplicate_active_email_is_rejected(db: AsyncConnection) -> None:
    tenant_id = await new_tenant(db)
    await scalar(db, INSERT_USER, **user_params(tenant_id, email="ana@empresatest.example"))

    assert await rejects(db, INSERT_USER, **user_params(tenant_id, email="ana@empresatest.example"))


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO cleo.faq_entries (tenant_id, question, answer, position) "
        "VALUES (:t, 'q', 'a', 1)",
        "INSERT INTO cleo.tenant_apis (tenant_id, tool, visibility, definition) "
        "VALUES (:t, 'get_debts', 'PRIVATE', '{}')",
        "INSERT INTO cleo.threads (tenant_id) VALUES (:t)",
    ],
)
async def test_rows_need_an_existing_tenant(db: AsyncConnection, sql: str) -> None:
    assert await rejects(db, sql, t=None)
    assert await rejects(db, sql, t=uuid.uuid4())


async def test_handoff_needs_a_tenant(db: AsyncConnection) -> None:
    tenant_id = await new_tenant(db)
    thread_id = await scalar(
        db, "INSERT INTO cleo.threads (tenant_id) VALUES (:t) RETURNING id", t=tenant_id
    )

    assert await rejects(
        db,
        "INSERT INTO cleo.handoffs (tenant_id, thread_id, kind, reason) "
        "VALUES (NULL, :th, 'LIVE', 'pide una persona')",
        th=thread_id,
    )


async def test_full_name_is_generated(db: AsyncConnection) -> None:
    tenant_id = await new_tenant(db)
    with_maternal = await scalar(db, INSERT_USER, **user_params(tenant_id))
    without_maternal = await scalar(db, INSERT_USER, **user_params(tenant_id, maternal=None))

    await db.execute(
        text("UPDATE cleo.users SET paternal_surname = 'Torres' WHERE id = :id"),
        {"id": with_maternal},
    )

    full = "SELECT full_name FROM cleo.users WHERE id = :id"
    assert await scalar(db, full, id=with_maternal) == "Ana Torres Vega"
    assert await scalar(db, full, id=without_maternal) == "Ana Ríos"


async def test_full_name_cannot_be_written(db: AsyncConnection) -> None:
    tenant_id = await new_tenant(db)
    user_id = await scalar(db, INSERT_USER, **user_params(tenant_id))

    savepoint = await db.begin_nested()
    with pytest.raises(Exception, match="generated"):
        await db.execute(
            text("UPDATE cleo.users SET full_name = 'x' WHERE id = :id"), {"id": user_id}
        )
    await savepoint.rollback()


async def test_document_is_unique_within_a_company(db: AsyncConnection) -> None:
    tenant_id = await new_tenant(db)
    await scalar(db, INSERT_USER, **user_params(tenant_id, doc="45879632"))

    assert await rejects(db, INSERT_USER, **user_params(tenant_id, doc="45879632"))
    other_tenant = await new_tenant(db)
    await scalar(db, INSERT_USER, **user_params(other_tenant, doc="45879632"))


async def test_unknown_document_type_is_rejected(db: AsyncConnection) -> None:
    tenant_id = await new_tenant(db)

    assert await rejects(db, INSERT_USER, **user_params(tenant_id, doc_type="LICENCIA"))


async def test_one_active_credential_per_user(db: AsyncConnection) -> None:
    user_id = await scalar(db, INSERT_USER, **user_params(await new_tenant(db)))
    insert = "INSERT INTO cleo.credentials (user_id, password_hash) VALUES (:u, 'hash')"
    await db.execute(text(insert), {"u": user_id})

    assert await rejects(db, insert, u=user_id)
    user_columns = await scalar(
        db,
        "SELECT count(*) FROM information_schema.columns "
        "WHERE table_schema = 'cleo' AND table_name = 'users' AND column_name LIKE '%password%'",
    )
    assert user_columns == 0


async def test_roles_are_assigned_once_per_pair(db: AsyncConnection) -> None:
    user_id = await scalar(db, INSERT_USER, **user_params(await new_tenant(db)))
    grant = """
        INSERT INTO cleo.user_roles (user_id, role_code) VALUES (:u, :r)
        ON CONFLICT (user_id, role_code) DO UPDATE SET deleted_at = NULL
    """
    for role in ("SUPERVISOR", "ADVISOR", "ADVISOR"):
        await db.execute(text(grant), {"u": user_id, "r": role})

    count = await scalar(db, "SELECT count(*) FROM cleo.user_roles WHERE user_id = :u", u=user_id)
    assert count == 2


async def test_new_user_is_not_available(db: AsyncConnection) -> None:
    user_id = await scalar(db, INSERT_USER, **user_params(await new_tenant(db)))

    assert (
        await scalar(db, "SELECT is_available FROM cleo.users WHERE id = :id", id=user_id) is False
    )


async def test_owner_has_no_company(db: AsyncConnection) -> None:
    user_id = await scalar(db, INSERT_USER, **user_params(None))

    assert await scalar(db, "SELECT tenant_id FROM cleo.users WHERE id = :id", id=user_id) is None


async def test_catalogs_exist(db: AsyncConnection) -> None:
    roles = (await db.execute(text("SELECT code FROM cleo.roles ORDER BY code"))).scalars().all()
    documents = (
        (await db.execute(text("SELECT code FROM cleo.document_types ORDER BY code")))
        .scalars()
        .all()
    )

    assert roles == ["ADMIN", "ADVISOR", "OWNER", "SUPERVISOR"]
    assert documents == ["DNI", "FOREIGN_ID", "PASSPORT", "RUC"]
