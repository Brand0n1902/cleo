"""Dependencies shared by the platform endpoints: database session, signed-in user, permissions.

Every endpoint that works on a company's data receives `tenant_id: TenantScope` and filters by it.
"""

from collections.abc import AsyncIterator, Callable, Coroutine
from typing import Annotated, Any
from uuid import UUID

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cleo.application.accounts import CurrentUser, read_session_token
from cleo.infrastructure.accounts import load_current_user
from cleo.infrastructure.db import get_session_factory
from cleo.infrastructure.models import Tenant
from cleo.infrastructure.settings import get_settings

SESSION_COOKIE = "cleo_session"


async def get_session() -> AsyncIterator[AsyncSession]:
    async with get_session_factory()() as session:
        yield session


DbSession = Annotated[AsyncSession, Depends(get_session)]


async def current_user(
    session: DbSession, cleo_session: Annotated[str | None, Cookie()] = None
) -> CurrentUser:
    user_id = (
        read_session_token(cleo_session, get_settings().session_secret) if cleo_session else None
    )
    user = await load_current_user(session, user_id) if user_id else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Tu sesión terminó. Vuelve a entrar.")
    return user


SignedIn = Annotated[CurrentUser, Depends(current_user)]


def require_roles(*roles: str) -> Callable[..., Coroutine[Any, Any, CurrentUser]]:
    """A dependency that lets through only users with at least one of `roles`."""
    allowed = frozenset(roles)

    async def check(user: SignedIn) -> CurrentUser:
        if not user.roles & allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "No tienes permiso para esta acción.")
        return user

    return check


async def tenant_scope(user: SignedIn, session: DbSession, tenant_id: UUID | None = None) -> UUID:
    """The company this request works on: the user's own, or the one the owner chose."""
    if not user.is_owner:
        if user.tenant_id is None or (tenant_id is not None and tenant_id != user.tenant_id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "No tienes acceso a esa empresa.")
        return user.tenant_id
    if tenant_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Elige una empresa.")
    exists = await session.scalar(
        select(Tenant.id).where(Tenant.id == tenant_id, Tenant.deleted_at.is_(None))
    )
    if exists is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La empresa no existe.")
    return tenant_id


TenantScope = Annotated[UUID, Depends(tenant_scope)]
