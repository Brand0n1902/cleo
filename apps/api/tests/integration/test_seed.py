"""The demo company seed, against a migrated Postgres (skipped without one)."""

import os
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import yaml
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from cleo.infrastructure.models import FaqEntry, PaymentMethod, Tenant
from cleo.infrastructure.seed import DEMO_USERS, parse_faq, seed_demo_users, seed_tenant

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
TENANTS = Path(__file__).parents[4] / "tenants"
EXPECTED_FAQ = (TENANTS / "cobranzas-demo.faq.md").read_text(encoding="utf-8")


def test_parse_faq_keeps_questions_in_order() -> None:
    faq = parse_faq("# Title\n\nIntro\n\n## First?\nOne.\n\n## Second?\nTwo\nlines.\n")

    assert faq == [("First?", "One."), ("Second?", "Two\nlines.")]


@pytest.fixture
async def sessions() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    assert TEST_DATABASE_URL is not None
    engine = create_async_engine(TEST_DATABASE_URL)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


@pytest.fixture
def demo_copy(tmp_path: Path) -> tuple[Path, str]:
    """The demo YAML under a unique slug, so the test never touches the real demo company."""
    data = yaml.safe_load((TENANTS / "cobranzas-demo.yaml").read_text(encoding="utf-8"))
    data["id"] = f"seed-test-{uuid.uuid4().hex[:8]}"
    (tmp_path / data["faq_file"]).write_text(
        (TENANTS / data["faq_file"]).read_text(encoding="utf-8"), encoding="utf-8"
    )
    path = tmp_path / "tenant.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return path, data["id"]


@pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL is not set")
async def test_seed_creates_the_company_once(
    sessions: async_sessionmaker[AsyncSession], demo_copy: tuple[Path, str]
) -> None:
    path, slug = demo_copy
    expected = parse_faq(EXPECTED_FAQ)
    try:
        assert await seed_tenant(sessions, path) is True
        assert await seed_tenant(sessions, path) is False

        async with sessions() as session:
            tenant = await session.scalar(select(Tenant).where(Tenant.slug == slug))
            assert tenant is not None
            assert tenant.name == "Cobranzas Demo"
            assert tenant.chat_color == "#1D4ED8"
            assert [h["day"] for h in tenant.business_hours] == [
                "MON",
                "TUE",
                "WED",
                "THU",
                "FRI",
                "SAT",
            ]
            assert tenant.business_hours[-1] == {
                "day": "SAT",
                "opens": "09:00:00",
                "closes": "13:00:00",
            }
            questions = (
                await session.scalars(
                    select(FaqEntry.question)
                    .where(FaqEntry.tenant_id == tenant.id)
                    .order_by(FaqEntry.position)
                )
            ).all()
            methods = await session.scalar(
                select(func.count()).where(PaymentMethod.tenant_id == tenant.id)
            )
        assert len(expected) == 15
        assert list(questions) == [q for q, _ in expected]
        assert methods == 3
    finally:
        async with sessions.begin() as session:
            ids = "(SELECT id FROM cleo.tenants WHERE slug = :slug)"
            for table in ("faq_entries", "payment_methods"):
                await session.execute(
                    text(f"DELETE FROM cleo.{table} WHERE tenant_id IN {ids}"), {"slug": slug}
                )
            await session.execute(
                text("DELETE FROM cleo.tenants WHERE slug = :slug"), {"slug": slug}
            )


@pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL is not set")
async def test_demo_users_exist_once_with_their_role(
    sessions: async_sessionmaker[AsyncSession],
) -> None:
    await seed_demo_users(sessions, "cobranzas-demo", "clave-de-prueba")
    assert await seed_demo_users(sessions, "cobranzas-demo", "clave-de-prueba") == []

    async with sessions() as session:
        for email, *_, role, _in_company in DEMO_USERS:
            rows = (
                await session.execute(
                    text(
                        "SELECT r.role_code FROM cleo.users u "
                        "JOIN cleo.user_roles r ON r.user_id = u.id "
                        "WHERE u.email = :e AND u.deleted_at IS NULL"
                    ),
                    {"e": email},
                )
            ).all()
            assert [row.role_code for row in rows] == [role]
