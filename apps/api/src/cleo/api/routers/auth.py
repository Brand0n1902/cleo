from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy import select

from cleo.api.deps import SESSION_COOKIE, DbSession, SignedIn, require_roles
from cleo.application.accounts import (
    SESSION_HOURS,
    CurrentUser,
    issue_session_token,
    verify_password,
)
from cleo.infrastructure.accounts import find_password_hash, load_current_user, record_login
from cleo.infrastructure.models import Tenant
from cleo.infrastructure.settings import get_settings

router = APIRouter()


class LoginRequest(BaseModel):
    email: str
    password: str


class TenantSummary(BaseModel):
    id: UUID
    name: str
    slug: str


class Me(BaseModel):
    id: UUID
    full_name: str
    email: str
    tenant: TenantSummary | None
    roles: list[str]


def _me(user: CurrentUser) -> Me:
    tenant = None
    if user.tenant_id and user.tenant_name and user.tenant_slug:
        tenant = TenantSummary(id=user.tenant_id, name=user.tenant_name, slug=user.tenant_slug)
    return Me(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        tenant=tenant,
        roles=sorted(user.roles),
    )


@router.post("/auth/login")
async def login(body: LoginRequest, session: DbSession, response: Response) -> Me:
    found = await find_password_hash(session, body.email)
    if not verify_password(body.password, found[1] if found else None) or found is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Correo o contraseña incorrectos.")
    user = await load_current_user(session, found[0])
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Correo o contraseña incorrectos.")
    await record_login(session, user.id)
    await session.commit()

    settings = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        issue_session_token(user.id, settings.session_secret),
        max_age=SESSION_HOURS * 3600,
        httponly=True,
        samesite="lax",
        secure=settings.session_cookie_secure,
        path="/api",
    )
    return _me(user)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/api")


@router.get("/auth/me")
async def me(user: SignedIn) -> Me:
    return _me(user)


@router.get("/tenants/options")
async def tenant_options(
    session: DbSession, _: Annotated[CurrentUser, Depends(require_roles("OWNER"))]
) -> list[TenantSummary]:
    rows = await session.execute(
        select(Tenant.id, Tenant.name, Tenant.slug)
        .where(Tenant.deleted_at.is_(None))
        .order_by(Tenant.name)
    )
    return [TenantSummary(id=r.id, name=r.name, slug=r.slug) for r in rows]
