"""Queries for managing companies (owner only). Deleted companies and users never count."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from cleo.application.companies import (
    DEFAULT_BUSINESS_DAYS,
    DEFAULT_CLOSES_AT,
    DEFAULT_OPENS_AT,
    CompanyData,
)
from cleo.infrastructure.models import Tenant, User
from cleo.infrastructure.users import friendly_integrity_errors


@dataclass(frozen=True)
class CompanyRow:
    tenant: Tenant
    user_count: int


_user_count = (
    select(func.count())
    .where(User.tenant_id == Tenant.id, User.deleted_at.is_(None))
    .correlate(Tenant)
    .scalar_subquery()
)


async def list_companies(session: AsyncSession) -> list[CompanyRow]:
    rows = await session.execute(
        select(Tenant, _user_count)
        .where(Tenant.deleted_at.is_(None))
        .order_by(func.lower(Tenant.name))
    )
    return [CompanyRow(tenant, count) for tenant, count in rows]


async def get_company(session: AsyncSession, tenant_id: UUID) -> CompanyRow | None:
    row = (
        await session.execute(
            select(Tenant, _user_count)
            .where(Tenant.id == tenant_id, Tenant.deleted_at.is_(None))
            .execution_options(populate_existing=True)
        )
    ).first()
    return CompanyRow(row[0], row[1]) if row else None


async def create_company(
    session: AsyncSession, data: CompanyData, assistant_name: str, timezone: str
) -> UUID:
    async with friendly_integrity_errors(session):
        tenant = Tenant(
            name=data.name,
            slug=data.slug,
            description=data.description,
            assistant_name=assistant_name,
            timezone=timezone,
            business_days=list(DEFAULT_BUSINESS_DAYS),
            opens_at=DEFAULT_OPENS_AT,
            closes_at=DEFAULT_CLOSES_AT,
        )
        session.add(tenant)
        await session.flush()
    return tenant.id


async def update_company(session: AsyncSession, tenant_id: UUID, data: CompanyData) -> None:
    async with friendly_integrity_errors(session):
        await session.execute(
            update(Tenant)
            .where(Tenant.id == tenant_id)
            .values(name=data.name, slug=data.slug, description=data.description)
        )


async def deactivate_company(session: AsyncSession, tenant_id: UUID) -> None:
    await session.execute(
        update(Tenant).where(Tenant.id == tenant_id).values(deleted_at=func.now())
    )
