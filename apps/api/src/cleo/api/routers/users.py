"""Platform users of a company, or of Cléo's team (`team=true`, owners only)."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from cleo.api.deps import DbSession, SignedIn, require_roles, tenant_scope
from cleo.application.accounts import CurrentUser, hash_password
from cleo.application.users import (
    Conflict,
    Forbidden,
    Invalid,
    NotFound,
    Rejected,
    UserData,
    check_access,
    check_deactivation,
    check_password,
    check_role_change,
    check_roles,
    clean_user_data,
)
from cleo.infrastructure.users import (
    UserRow,
    create_user,
    deactivate_user,
    get_user_row,
    list_document_types,
    list_users,
    set_password,
    update_user,
)

router = APIRouter(dependencies=[Depends(require_roles("OWNER", "ADMIN"))])
ROLE_ORDER = ("OWNER", "ADMIN", "SUPERVISOR", "ADVISOR")
_STATUS = {
    Invalid: status.HTTP_422_UNPROCESSABLE_CONTENT,
    Forbidden: status.HTTP_403_FORBIDDEN,
    Conflict: status.HTTP_409_CONFLICT,
    NotFound: status.HTTP_404_NOT_FOUND,
}


@contextmanager
def rejections_as_http() -> Iterator[None]:
    """Turn a broken rule into the API's error: {"detail": "<Spanish message>"}."""
    try:
        yield
    except Rejected as rejected:
        raise HTTPException(_STATUS[type(rejected)], rejected.message) from None


class DocumentTypeOut(BaseModel):
    code: str
    name: str


class UserIn(BaseModel):
    first_name: str
    paternal_surname: str
    maternal_surname: str | None = None
    document_type: str
    document_number: str
    email: str
    roles: list[str] = []


class NewUser(UserIn):
    password: str


class PasswordIn(BaseModel):
    password: str


class PlatformUser(BaseModel):
    id: UUID
    first_name: str
    paternal_surname: str
    maternal_surname: str | None
    full_name: str
    document_type: str
    document_number: str
    email: str
    roles: list[str]
    is_available: bool
    last_login_at: datetime | None


def _out(row: UserRow) -> PlatformUser:
    user = row.user
    return PlatformUser(
        id=user.id,
        first_name=user.first_name,
        paternal_surname=user.paternal_surname,
        maternal_surname=user.maternal_surname,
        full_name=user.full_name,
        document_type=user.document_type,
        document_number=user.document_number,
        email=user.email,
        roles=[role for role in ROLE_ORDER if role in row.roles],
        is_available=user.is_available,
        last_login_at=row.last_login_at,
    )


async def users_scope(
    user: SignedIn, session: DbSession, tenant_id: UUID | None = None, team: bool = False
) -> UUID | None:
    """The company whose users this request manages; None for Cléo's team (owners only)."""
    if not team:
        return await tenant_scope(user, session, tenant_id)
    if not user.is_owner:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No tienes permiso para esta acción.")
    return None


UsersScope = Annotated[UUID | None, Depends(users_scope)]


async def _reachable(session: DbSession, actor: CurrentUser, user_id: UUID) -> UserRow:
    row = await get_user_row(session, user_id)
    with rejections_as_http():
        if row is None:
            raise NotFound("El usuario no existe.")
        check_access(actor, row.user.tenant_id)
    assert row is not None
    return row


def _clean(body: UserIn) -> UserData:
    return clean_user_data(
        body.first_name,
        body.paternal_surname,
        body.maternal_surname,
        body.document_type,
        body.document_number,
        body.email,
    )


@router.get("/document-types")
async def document_types(session: DbSession) -> list[DocumentTypeOut]:
    return [DocumentTypeOut(code=t.code, name=t.name) for t in await list_document_types(session)]


@router.get("/users")
async def users(scope: UsersScope, session: DbSession) -> list[PlatformUser]:
    return [_out(row) for row in await list_users(session, scope)]


@router.post("/users", status_code=status.HTTP_201_CREATED)
async def create(body: NewUser, scope: UsersScope, session: DbSession) -> PlatformUser:
    with rejections_as_http():
        data = _clean(body)
        roles = check_roles(body.roles, is_team=scope is None)
        password = check_password(body.password)
        user_id = await create_user(session, scope, data, hash_password(password), roles)
    row = await get_user_row(session, user_id)
    await session.commit()
    assert row is not None
    return _out(row)


@router.put("/users/{user_id}")
async def edit(user_id: UUID, body: UserIn, actor: SignedIn, session: DbSession) -> PlatformUser:
    target = await _reachable(session, actor, user_id)
    with rejections_as_http():
        data = _clean(body)
        roles = check_roles(body.roles, is_team=target.user.tenant_id is None)
        check_role_change(actor, user_id, target.roles, roles)
        await update_user(session, user_id, data, roles)
    row = await get_user_row(session, user_id)
    await session.commit()
    assert row is not None
    return _out(row)


@router.put("/users/{user_id}/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    user_id: UUID, body: PasswordIn, actor: SignedIn, session: DbSession
) -> None:
    await _reachable(session, actor, user_id)
    with rejections_as_http():
        password = check_password(body.password)
    await set_password(session, user_id, hash_password(password))
    await session.commit()


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate(user_id: UUID, actor: SignedIn, session: DbSession) -> None:
    await _reachable(session, actor, user_id)
    with rejections_as_http():
        check_deactivation(actor, user_id)
    await deactivate_user(session, user_id)
    await session.commit()
