"""Queries for managing platform users. Deleted users, credentials and roles never count.

Uniqueness is left to the partial unique indexes: their violations become `Conflict`.
"""

from collections import defaultdict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from cleo.application.users import Conflict, Invalid, UserData
from cleo.infrastructure.models import Credential, DocumentType, User, UserRole

_CONFLICTS = {
    "uq_users_email": "Ya existe un usuario con ese correo.",
    "uq_users_tenant_document": "Ya existe un usuario de esta empresa con ese documento.",
    "uq_tenants_slug": "Ya existe una empresa con esa dirección.",
}


@dataclass(frozen=True)
class UserRow:
    user: User
    roles: frozenset[str]
    last_login_at: datetime | None


@asynccontextmanager
async def friendly_integrity_errors(session: AsyncSession) -> AsyncIterator[None]:
    """Run writes in a savepoint and turn unique/foreign-key violations into Rejected."""
    try:
        async with session.begin_nested():
            yield
    except IntegrityError as error:
        name = getattr(getattr(error.orig, "diag", None), "constraint_name", None) or ""
        if name in _CONFLICTS:
            raise Conflict(_CONFLICTS[name]) from None
        if "document_type" in name:
            raise Invalid("Elige un tipo de documento válido.") from None
        raise


async def list_document_types(session: AsyncSession) -> list[DocumentType]:
    rows = await session.scalars(
        select(DocumentType).where(DocumentType.deleted_at.is_(None)).order_by(DocumentType.name)
    )
    return list(rows)


async def _roles_of(session: AsyncSession, user_ids: list[UUID]) -> dict[UUID, frozenset[str]]:
    rows = await session.execute(
        select(UserRole.user_id, UserRole.role_code).where(
            UserRole.user_id.in_(user_ids), UserRole.deleted_at.is_(None)
        )
    )
    roles: dict[UUID, set[str]] = defaultdict(set)
    for user_id, role in rows:
        roles[user_id].add(role)
    return {user_id: frozenset(codes) for user_id, codes in roles.items()}


async def list_users(session: AsyncSession, tenant_id: UUID | None) -> list[UserRow]:
    """Active users of a company, or of Cléo's team when `tenant_id` is None."""
    in_scope = User.tenant_id.is_(None) if tenant_id is None else User.tenant_id == tenant_id
    rows = (
        await session.execute(
            select(User, Credential.last_login_at)
            .outerjoin(
                Credential, (Credential.user_id == User.id) & Credential.deleted_at.is_(None)
            )
            .where(in_scope, User.deleted_at.is_(None))
            .order_by(func.lower(User.full_name))
        )
    ).all()
    roles = await _roles_of(session, [user.id for user, _ in rows])
    return [UserRow(user, roles.get(user.id, frozenset()), last) for user, last in rows]


async def get_user_row(session: AsyncSession, user_id: UUID) -> UserRow | None:
    row = (
        await session.execute(
            select(User, Credential.last_login_at)
            .outerjoin(
                Credential, (Credential.user_id == User.id) & Credential.deleted_at.is_(None)
            )
            .where(User.id == user_id, User.deleted_at.is_(None))
            # Writes go through UPDATE statements: reload instead of using stale attributes.
            .execution_options(populate_existing=True)
        )
    ).first()
    if row is None:
        return None
    user, last = row
    roles = await _roles_of(session, [user.id])
    return UserRow(user, roles.get(user.id, frozenset()), last)


async def set_roles(session: AsyncSession, user_id: UUID, roles: frozenset[str]) -> None:
    """Grant `roles` (re-granting clears deleted_at) and soft-delete the others."""
    await session.execute(
        update(UserRole)
        .where(
            UserRole.user_id == user_id,
            UserRole.role_code.not_in(roles),
            UserRole.deleted_at.is_(None),
        )
        .values(deleted_at=func.now())
    )
    for role in roles:
        await session.execute(
            insert(UserRole)
            .values(user_id=user_id, role_code=role)
            .on_conflict_do_update(
                index_elements=[UserRole.user_id, UserRole.role_code], set_={"deleted_at": None}
            )
        )


async def create_user(
    session: AsyncSession,
    tenant_id: UUID | None,
    data: UserData,
    password_hash: str,
    roles: frozenset[str],
) -> UUID:
    async with friendly_integrity_errors(session):
        user = User(tenant_id=tenant_id, **vars(data))
        session.add(user)
        await session.flush()
        session.add(Credential(user_id=user.id, password_hash=password_hash))
        await set_roles(session, user.id, roles)
        await session.flush()
    return user.id


async def update_user(
    session: AsyncSession, user_id: UUID, data: UserData, roles: frozenset[str]
) -> None:
    async with friendly_integrity_errors(session):
        await session.execute(update(User).where(User.id == user_id).values(**vars(data)))
        await set_roles(session, user_id, roles)


async def set_password(session: AsyncSession, user_id: UUID, password_hash: str) -> None:
    await session.execute(
        update(Credential)
        .where(Credential.user_id == user_id, Credential.deleted_at.is_(None))
        .values(password_hash=password_hash)
    )


async def deactivate_user(session: AsyncSession, user_id: UUID) -> None:
    """Soft-delete the user with their credential and roles, in the caller's transaction."""
    for model in (UserRole, Credential):
        await session.execute(
            update(model)
            .where(model.user_id == user_id, model.deleted_at.is_(None))
            .values(deleted_at=func.now())
        )
    await session.execute(update(User).where(User.id == user_id).values(deleted_at=func.now()))
