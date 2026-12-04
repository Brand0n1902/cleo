"""«Mi empresa»: profile, chat color, FAQ and payment methods of the company (OWNER, ADMIN)."""

from datetime import time
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from cleo.api.deps import DbSession, TenantScope, require_roles
from cleo.application.tenant_settings import (
    FaqIn,
    InvalidSettings,
    PaymentMethodIn,
    ProfileIn,
    check_faq,
    check_payment_method,
    check_profile,
)
from cleo.infrastructure import tenant_settings as store
from cleo.infrastructure.models import FaqEntry, PaymentMethod

router = APIRouter(dependencies=[Depends(require_roles("OWNER", "ADMIN"))])

NOT_FOUND = "Ese elemento ya no existe. Recarga la página."
STALE = "La lista cambió mientras la editabas. Recarga e inténtalo de nuevo."


class Profile(BaseModel):
    slug: str
    name: str
    description: str
    assistant_name: str
    chat_color: str
    timezone: str
    business_days: list[str]
    opens_at: time
    closes_at: time
    phone: str
    whatsapp: str
    email: str
    judicial_contact: str


class FaqOut(BaseModel):
    id: UUID
    question: str
    answer: str
    position: int


class PaymentMethodOut(BaseModel):
    id: UUID
    name: str
    instructions: str
    position: int


class Order(BaseModel):
    ids: list[UUID]


def _profile(row: Any) -> Profile:
    return Profile.model_validate(row, from_attributes=True)


def _faq(row: Any) -> FaqOut:
    return FaqOut.model_validate(row, from_attributes=True)


def _method(row: Any) -> PaymentMethodOut:
    return PaymentMethodOut.model_validate(row, from_attributes=True)


def _invalid(error: InvalidSettings) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, error.message)


@router.get("/company")
async def read_profile(session: DbSession, tenant_id: TenantScope) -> Profile:
    return _profile(await store.get_profile(session, tenant_id))


@router.put("/company")
async def save_profile(body: ProfileIn, session: DbSession, tenant_id: TenantScope) -> Profile:
    try:
        profile = check_profile(body)
    except InvalidSettings as error:
        raise _invalid(error) from None
    row = await store.update_profile(session, tenant_id, profile)
    await session.commit()
    return _profile(row)


# --- FAQ ---


@router.get("/company/faq")
async def list_faq(session: DbSession, tenant_id: TenantScope) -> list[FaqOut]:
    return [_faq(row) for row in await store.list_items(session, FaqEntry, tenant_id)]


@router.post("/company/faq", status_code=status.HTTP_201_CREATED)
async def add_faq(body: FaqIn, session: DbSession, tenant_id: TenantScope) -> FaqOut:
    values = _checked(check_faq, body)
    row = await store.create_item(session, FaqEntry, tenant_id, values)
    await session.commit()
    return _faq(row)


@router.put("/company/faq/order")
async def reorder_faq(body: Order, session: DbSession, tenant_id: TenantScope) -> list[FaqOut]:
    rows = await _reorder(session, FaqEntry, tenant_id, body.ids)
    return [_faq(row) for row in rows]


@router.put("/company/faq/{item_id}")
async def edit_faq(
    item_id: UUID, body: FaqIn, session: DbSession, tenant_id: TenantScope
) -> FaqOut:
    values = _checked(check_faq, body)
    row = await store.update_item(session, FaqEntry, tenant_id, item_id, values)
    return _faq(await _committed(session, row))


@router.delete("/company/faq/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_faq(item_id: UUID, session: DbSession, tenant_id: TenantScope) -> None:
    await _delete(session, FaqEntry, tenant_id, item_id)


# --- Payment methods ---


@router.get("/company/payment-methods")
async def list_methods(session: DbSession, tenant_id: TenantScope) -> list[PaymentMethodOut]:
    return [_method(row) for row in await store.list_items(session, PaymentMethod, tenant_id)]


@router.post("/company/payment-methods", status_code=status.HTTP_201_CREATED)
async def add_method(
    body: PaymentMethodIn, session: DbSession, tenant_id: TenantScope
) -> PaymentMethodOut:
    values = _checked(check_payment_method, body)
    row = await store.create_item(session, PaymentMethod, tenant_id, values)
    await session.commit()
    return _method(row)


@router.put("/company/payment-methods/order")
async def reorder_methods(
    body: Order, session: DbSession, tenant_id: TenantScope
) -> list[PaymentMethodOut]:
    rows = await _reorder(session, PaymentMethod, tenant_id, body.ids)
    return [_method(row) for row in rows]


@router.put("/company/payment-methods/{item_id}")
async def edit_method(
    item_id: UUID, body: PaymentMethodIn, session: DbSession, tenant_id: TenantScope
) -> PaymentMethodOut:
    values = _checked(check_payment_method, body)
    row = await store.update_item(session, PaymentMethod, tenant_id, item_id, values)
    return _method(await _committed(session, row))


@router.delete("/company/payment-methods/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_method(item_id: UUID, session: DbSession, tenant_id: TenantScope) -> None:
    await _delete(session, PaymentMethod, tenant_id, item_id)


# --- Shared by both lists ---


def _checked[T: BaseModel](check: Any, body: T) -> dict[str, Any]:
    try:
        clean: T = check(body)
    except InvalidSettings as error:
        raise _invalid(error) from None
    return clean.model_dump()


async def _committed(session: DbSession, row: Any) -> Any:
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    await session.commit()
    return row


async def _reorder(
    session: DbSession, model: store.ListModel, tenant_id: UUID, ids: list[UUID]
) -> list[store.ListRow]:
    try:
        rows = await store.reorder_items(session, model, tenant_id, ids)
    except store.StaleOrder:
        raise HTTPException(status.HTTP_409_CONFLICT, STALE) from None
    await session.commit()
    return rows


async def _delete(
    session: DbSession, model: store.ListModel, tenant_id: UUID, item_id: UUID
) -> None:
    if not await store.delete_item(session, model, tenant_id, item_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    await session.commit()
