"""Dashboard query: conversations and escalations per month, grouped in the database."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cleo.infrastructure.models import Handoff, Tenant, Thread


async def tenant_timezone(session: AsyncSession, tenant_id: UUID) -> str:
    return (
        await session.execute(select(Tenant.timezone).where(Tenant.id == tenant_id))
    ).scalar_one()


async def count_by_month(
    session: AsyncSession, tenant_id: UUID, timezone: str, since: datetime
) -> dict[str, tuple[int, int]]:
    """{"YYYY-MM": (conversations, escalated)} for threads created since `since`.

    A thread with several handoffs counts once; deleted threads and handoffs never count.
    """
    month = func.to_char(
        func.date_trunc("month", func.timezone(timezone, Thread.created_at)), "YYYY-MM"
    )
    has_handoff = exists().where(Handoff.thread_id == Thread.id, Handoff.deleted_at.is_(None))
    rows = await session.execute(
        select(
            month.label("month"),
            func.count().label("conversations"),
            func.count().filter(has_handoff).label("escalated"),
        )
        .where(
            Thread.tenant_id == tenant_id,
            Thread.deleted_at.is_(None),
            Thread.created_at >= since,
        )
        .group_by(month)
    )
    return {row.month: (row.conversations, row.escalated) for row in rows}
