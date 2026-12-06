"""Companies read from the database (skipped without TEST_DATABASE_URL)."""

import os
import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from cleo.infrastructure.tenants import get_faq, get_tenant_by_id, get_tenant_by_slug

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    """A session whose work is rolled back at the end."""
    assert TEST_DATABASE_URL is not None
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        yield AsyncSession(bind=connection, expire_on_commit=False)
        await transaction.rollback()
    await engine.dispose()


async def make_tenant(session: AsyncSession) -> tuple[uuid.UUID, str]:
    slug = f"dir-{uuid.uuid4().hex[:8]}"
    tenant_id = (
        await session.execute(
            text(
                """
                INSERT INTO cleo.tenants (slug, name, assistant_name, timezone, business_hours,
                                          phone)
                VALUES (:slug, 'Empresa Dir', 'Cléo', 'America/Lima',
                        '[{"day": "MON", "opens": "09:00", "closes": "18:00"},
                          {"day": "SAT", "opens": "09:00", "closes": "13:00"}]',
                        '01 555 0100')
                RETURNING id
                """
            ),
            {"slug": slug},
        )
    ).scalar_one()
    for position, name in ((2, "Segundo"), (1, "Primero"), (3, "Borrado")):
        await session.execute(
            text(
                "INSERT INTO cleo.payment_methods (tenant_id, name, instructions, position, "
                "deleted_at) VALUES (:t, :n, 'cómo', :p, CASE WHEN :d THEN now() END)"
            ),
            {"t": tenant_id, "n": name, "p": position, "d": name == "Borrado"},
        )
    return tenant_id, slug


async def test_active_tenant_by_slug_and_id(session: AsyncSession) -> None:
    tenant_id, slug = await make_tenant(session)

    by_slug = await get_tenant_by_slug(session, slug)
    by_id = await get_tenant_by_id(session, tenant_id)

    assert by_slug is not None
    assert by_slug == by_id
    assert by_slug.display_name == "Empresa Dir"
    assert [(d.day, str(d.closes)) for d in by_slug.support.business_hours.days] == [
        ("MON", "18:00:00"),
        ("SAT", "13:00:00"),
    ]
    assert [m.name for m in by_slug.payment_methods] == ["Primero", "Segundo"]


async def test_deleted_tenant_is_not_found(session: AsyncSession) -> None:
    tenant_id, slug = await make_tenant(session)
    await session.execute(
        text("UPDATE cleo.tenants SET deleted_at = now() WHERE id = :id"), {"id": tenant_id}
    )

    assert await get_tenant_by_slug(session, slug) is None
    assert await get_tenant_by_id(session, tenant_id) is None


async def test_faq_skips_deleted_questions_and_keeps_order(session: AsyncSession) -> None:
    tenant_id, _ = await make_tenant(session)
    for position, question, deleted in ((2, "¿B?", False), (1, "¿A?", False), (3, "¿C?", True)):
        await session.execute(
            text(
                "INSERT INTO cleo.faq_entries (tenant_id, question, answer, position, deleted_at) "
                "VALUES (:t, :q, 'r', :p, CASE WHEN :d THEN now() END)"
            ),
            {"t": tenant_id, "q": question, "p": position, "d": deleted},
        )

    assert [entry.question for entry in await get_faq(session, tenant_id)] == ["¿A?", "¿B?"]
