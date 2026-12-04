"""Companies that use Cléo, managed by Cléo's team (owners only)."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from cleo.api.deps import DbSession, require_roles
from cleo.api.routers.users import rejections_as_http
from cleo.application.companies import clean_assistant_name, clean_company_data, clean_timezone
from cleo.infrastructure.companies import (
    CompanyRow,
    create_company,
    deactivate_company,
    get_company,
    list_companies,
    update_company,
)

router = APIRouter(dependencies=[Depends(require_roles("OWNER"))])


class CompanyIn(BaseModel):
    name: str
    slug: str | None = None
    description: str | None = None


class NewCompany(CompanyIn):
    assistant_name: str | None = None
    timezone: str | None = None


class Company(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str
    assistant_name: str
    timezone: str
    user_count: int
    created_at: datetime


def _out(row: CompanyRow) -> Company:
    tenant = row.tenant
    return Company(
        id=tenant.id,
        name=tenant.name,
        slug=tenant.slug,
        description=tenant.description,
        assistant_name=tenant.assistant_name,
        timezone=tenant.timezone,
        user_count=row.user_count,
        created_at=tenant.created_at,
    )


async def _existing(session: DbSession, tenant_id: UUID) -> CompanyRow:
    row = await get_company(session, tenant_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La empresa no existe.")
    return row


@router.get("/companies")
async def companies(session: DbSession) -> list[Company]:
    return [_out(row) for row in await list_companies(session)]


@router.post("/companies", status_code=status.HTTP_201_CREATED)
async def create(body: NewCompany, session: DbSession) -> Company:
    with rejections_as_http():
        data = clean_company_data(body.name, body.slug, body.description)
        assistant_name = clean_assistant_name(body.assistant_name)
        timezone = clean_timezone(body.timezone)
        tenant_id = await create_company(session, data, assistant_name, timezone)
    row = await _existing(session, tenant_id)
    await session.commit()
    return _out(row)


@router.put("/companies/{tenant_id}")
async def edit(tenant_id: UUID, body: CompanyIn, session: DbSession) -> Company:
    await _existing(session, tenant_id)
    with rejections_as_http():
        data = clean_company_data(body.name, body.slug, body.description)
        await update_company(session, tenant_id, data)
    row = await _existing(session, tenant_id)
    await session.commit()
    return _out(row)


@router.delete("/companies/{tenant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate(tenant_id: UUID, session: DbSession) -> None:
    await _existing(session, tenant_id)
    await deactivate_company(session, tenant_id)
    await session.commit()
