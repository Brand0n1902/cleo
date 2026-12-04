"""Load the demo data into the database: `python -m cleo.infrastructure.seed`.

Creates the demo company from tenants/, its APIs and the demo users. Whatever already exists is left
untouched, so running it again never duplicates rows nor overwrites changes made from the platform.
"""

import asyncio
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from cleo.application.accounts import hash_password
from cleo.application.integrations import DEFAULT_KEY_HEADER, TOOLS, ApiDefinition
from cleo.infrastructure.db import get_session_factory
from cleo.infrastructure.integrations import save_apis
from cleo.infrastructure.models import (
    Credential,
    FaqEntry,
    PaymentMethod,
    Tenant,
    TenantApi,
    User,
    UserRole,
)
from cleo.infrastructure.settings import get_settings
from cleo.infrastructure.tenants import read_tenant_file


def parse_faq(markdown: str) -> list[tuple[str, str]]:
    """Each `## Question` heading and the text under it, in order."""
    entries: list[tuple[str, str]] = []
    for block in markdown.split("\n## ")[1:]:
        question, _, answer = block.partition("\n")
        entries.append((question.strip(), answer.strip()))
    return entries


async def seed_tenant(sessions: async_sessionmaker[AsyncSession], path: Path) -> bool:
    """Create the company described by `path`. False if it already existed."""
    raw, faq_file = read_tenant_file(path)
    async with sessions.begin() as session:
        existing = await session.scalar(
            select(Tenant.id).where(Tenant.slug == raw.id, Tenant.deleted_at.is_(None))
        )
        if existing is not None:
            return False

        hours = raw.support.business_hours
        tenant = Tenant(
            slug=raw.id,
            name=raw.display_name,
            description=raw.description,
            assistant_name=raw.assistant_name,
            timezone=raw.timezone,
            chat_color=raw.chat_color,
            business_days=list(hours.days),
            opens_at=hours.opens,
            closes_at=hours.closes,
            phone=raw.support.phone,
            whatsapp=raw.support.whatsapp,
            email=raw.support.email,
            judicial_contact=raw.support.judicial_contact,
        )
        session.add(tenant)
        await session.flush()

        faq = parse_faq(faq_file.read_text(encoding="utf-8"))
        session.add_all(
            FaqEntry(tenant_id=tenant.id, question=q, answer=a, position=i)
            for i, (q, a) in enumerate(faq, start=1)
        )
        session.add_all(
            PaymentMethod(tenant_id=tenant.id, name=m.name, instructions=m.how, position=i)
            for i, m in enumerate(raw.payment_methods, start=1)
        )
    return True


# (email, first name, paternal surname, maternal surname, DNI, role, belongs to the demo company)
DEMO_USERS = (
    ("owner@cleo.example", "Olivia", "Paredes", "Luna", "70000001", "OWNER", False),
    ("admin@cobranzasdemo.example", "Andrés", "Salinas", "Mora", "70000002", "ADMIN", True),
    ("supervisor@cobranzasdemo.example", "Sofía", "Campos", "Ruiz", "70000003", "SUPERVISOR", True),
    ("asesor@cobranzasdemo.example", "Diego", "Quispe", None, "70000004", "ADVISOR", True),
)


async def seed_demo_users(
    sessions: async_sessionmaker[AsyncSession], tenant_slug: str, password: str
) -> list[str]:
    """Create the demo users that do not exist yet. Returns the emails created."""
    created: list[str] = []
    async with sessions.begin() as session:
        tenant_id = await session.scalar(
            select(Tenant.id).where(Tenant.slug == tenant_slug, Tenant.deleted_at.is_(None))
        )
        for email, first, paternal, maternal, dni, role, in_company in DEMO_USERS:
            exists = await session.scalar(
                select(User.id).where(User.email == email, User.deleted_at.is_(None))
            )
            if exists is not None:
                continue
            user = User(
                tenant_id=tenant_id if in_company else None,
                first_name=first,
                paternal_surname=paternal,
                maternal_surname=maternal,
                document_type="DNI",
                document_number=dni,
                email=email,
                is_available=role == "ADVISOR",
            )
            session.add(user)
            await session.flush()
            session.add(Credential(user_id=user.id, password_hash=hash_password(password)))
            session.add(UserRole(user_id=user.id, role_code=role))
            created.append(email)
    return created


async def seed_tenant_apis(
    sessions: async_sessionmaker[AsyncSession], tenant_slug: str, base_url: str, api_key: str
) -> list[str]:
    """Point the tools that have no API yet to `base_url` (Cléo's standard contract).

    Returns the tools created. Existing ones, edited or deleted from the platform, stay as they are.
    """
    async with sessions.begin() as session:
        tenant_id = await session.scalar(
            select(Tenant.id).where(Tenant.slug == tenant_slug, Tenant.deleted_at.is_(None))
        )
        if tenant_id is None:
            return []
        # Deleted rows count too: a tool the company removed must not come back on restart.
        existing = set(
            await session.scalars(select(TenantApi.tool).where(TenantApi.tenant_id == tenant_id))
        )
        missing = [
            ApiDefinition(
                tool=tool,
                visibility="PRIVATE",
                method=spec.methods[0],
                url=base_url.rstrip("/") + spec.standard_path,
                auth_type="api_key",
                auth_header=DEFAULT_KEY_HEADER,
                timeout_seconds=5,
                secret=api_key,
            )
            for tool, spec in TOOLS.items()
            if tool not in existing
        ]
        await save_apis(session, tenant_id, missing)
    return [api.tool for api in missing]


async def main() -> None:
    settings = get_settings()
    path = settings.tenant_config_path
    sessions = get_session_factory()
    created = await seed_tenant(sessions, path)
    print(f"{path.stem}: {'creada' if created else 'ya existía, sin cambios'}")
    raw, _ = read_tenant_file(path)
    users = await seed_demo_users(sessions, raw.id, settings.demo_users_password)
    print(f"Usuarios de prueba creados: {', '.join(users) if users else 'ninguno (ya existían)'}")
    apis = await seed_tenant_apis(
        sessions, raw.id, settings.cobranzas_demo_api_url, settings.cobranzas_demo_api_key
    )
    print(f"APIs de la empresa creadas: {', '.join(apis) if apis else 'ninguna (ya existían)'}")


if __name__ == "__main__":
    asyncio.run(main())
