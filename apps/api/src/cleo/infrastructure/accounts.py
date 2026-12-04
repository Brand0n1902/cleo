"""Queries for platform accounts. Deleted users, credentials and companies never count."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from cleo.application.accounts import CurrentUser
from cleo.infrastructure.models import Credential, Tenant, User, UserRole


async def find_password_hash(session: AsyncSession, email: str) -> tuple[UUID, str] | None:
    row = (
        await session.execute(
            select(User.id, Credential.password_hash)
            .join(Credential, Credential.user_id == User.id)
            .outerjoin(Tenant, Tenant.id == User.tenant_id)
            .where(
                User.email == email.strip().lower(),
                User.deleted_at.is_(None),
                Credential.deleted_at.is_(None),
                (User.tenant_id.is_(None)) | (Tenant.deleted_at.is_(None)),
            )
        )
    ).first()
    return (row.id, row.password_hash) if row else None


async def load_current_user(session: AsyncSession, user_id: UUID) -> CurrentUser | None:
    row = (
        await session.execute(
            select(User, Tenant)
            .outerjoin(Tenant, Tenant.id == User.tenant_id)
            .where(
                User.id == user_id,
                User.deleted_at.is_(None),
                (User.tenant_id.is_(None)) | (Tenant.deleted_at.is_(None)),
            )
        )
    ).first()
    if row is None:
        return None
    user, tenant = row
    roles = await session.scalars(
        select(UserRole.role_code).where(UserRole.user_id == user_id, UserRole.deleted_at.is_(None))
    )
    return CurrentUser(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        tenant_id=user.tenant_id,
        tenant_name=tenant.name if tenant else None,
        tenant_slug=tenant.slug if tenant else None,
        roles=frozenset(roles),
    )


async def record_login(session: AsyncSession, user_id: UUID) -> None:
    await session.execute(
        update(Credential)
        .where(Credential.user_id == user_id, Credential.deleted_at.is_(None))
        .values(last_login_at=datetime.now(UTC))
    )
