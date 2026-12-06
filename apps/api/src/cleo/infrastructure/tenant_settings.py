"""Queries behind "Mi empresa": the company profile and its ordered lists (FAQ, payment methods).

Every query filters by tenant and by deleted_at IS NULL. Deleting sets deleted_at.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from cleo.application.tenant_settings import ProfileIn
from cleo.infrastructure.models import FaqEntry, PaymentMethod, Tenant

ListModel = type[FaqEntry] | type[PaymentMethod]
ListRow = FaqEntry | PaymentMethod


class StaleOrder(Exception):
    """The ids sent to reorder are not exactly the active items."""


async def get_profile(session: AsyncSession, tenant_id: UUID) -> Tenant:
    tenant = await session.scalar(
        select(Tenant).where(Tenant.id == tenant_id, Tenant.deleted_at.is_(None))
    )
    if tenant is None:  # TenantScope already checked it; deleted in between.
        raise LookupError(tenant_id)
    return tenant


async def update_profile(session: AsyncSession, tenant_id: UUID, profile: ProfileIn) -> Tenant:
    tenant = await get_profile(session, tenant_id)
    # mode="json": the business hours go to a JSONB column as text, not as time objects.
    for field, value in profile.model_dump(mode="json").items():
        setattr(tenant, field, value)
    await session.flush()
    await session.refresh(tenant)
    return tenant


async def list_items(session: AsyncSession, model: ListModel, tenant_id: UUID) -> list[ListRow]:
    rows: list[ListRow] = list(
        await session.scalars(
            select(model)
            .where(model.tenant_id == tenant_id, model.deleted_at.is_(None))
            .order_by(model.position, model.created_at)
        )
    )
    return rows


async def create_item(
    session: AsyncSession, model: ListModel, tenant_id: UUID, values: dict[str, Any]
) -> ListRow:
    last = await session.scalar(
        select(func.max(model.position)).where(
            model.tenant_id == tenant_id, model.deleted_at.is_(None)
        )
    )
    row = model(tenant_id=tenant_id, position=(last or 0) + 1, **values)
    session.add(row)
    await session.flush()
    await session.refresh(row)
    return row


async def update_item(
    session: AsyncSession, model: ListModel, tenant_id: UUID, item_id: UUID, values: dict[str, Any]
) -> ListRow | None:
    row = await _find(session, model, tenant_id, item_id)
    if row is None:
        return None
    for field, value in values.items():
        setattr(row, field, value)
    await session.flush()
    await session.refresh(row)
    return row


async def delete_item(
    session: AsyncSession, model: ListModel, tenant_id: UUID, item_id: UUID
) -> bool:
    row = await _find(session, model, tenant_id, item_id)
    if row is None:
        return False
    row.deleted_at = func.now()
    await session.flush()
    return True


async def reorder_items(
    session: AsyncSession, model: ListModel, tenant_id: UUID, ids: list[UUID]
) -> list[ListRow]:
    current = {row.id for row in await list_items(session, model, tenant_id)}
    if len(ids) != len(current) or set(ids) != current:
        raise StaleOrder
    for position, item_id in enumerate(ids, start=1):
        await session.execute(update(model).where(model.id == item_id).values(position=position))
    session.expire_all()
    return await list_items(session, model, tenant_id)


async def _find(
    session: AsyncSession, model: ListModel, tenant_id: UUID, item_id: UUID
) -> ListRow | None:
    row: ListRow | None = await session.scalar(
        select(model).where(
            model.id == item_id, model.tenant_id == tenant_id, model.deleted_at.is_(None)
        )
    )
    return row
