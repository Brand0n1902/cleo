from datetime import UTC, datetime, time
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from cleo.api.deps import DbSession, TenantScope, require_roles
from cleo.application.dashboard import fill_months, month_starts
from cleo.infrastructure.dashboard import count_by_month, tenant_timezone

router = APIRouter()


class MonthOut(BaseModel):
    month: str
    conversations: int
    escalated: int
    resolved_by_cleo: int


class Dashboard(BaseModel):
    timezone: str
    months: list[MonthOut]


@router.get("/dashboard", dependencies=[Depends(require_roles("OWNER", "ADMIN", "SUPERVISOR"))])
async def dashboard(
    tenant_id: TenantScope,
    session: DbSession,
    months: Annotated[int, Query(ge=2, le=24)] = 6,
) -> Dashboard:
    """Conversations, escalated and resolved without a person per month, oldest first."""
    timezone = await tenant_timezone(session, tenant_id)
    starts = month_starts(datetime.now(UTC), timezone, months)
    since = datetime.combine(starts[0], time.min, tzinfo=ZoneInfo(timezone))
    counts = await count_by_month(session, tenant_id, timezone, since)
    return Dashboard(
        timezone=timezone,
        months=[
            MonthOut(
                month=m.month,
                conversations=m.conversations,
                escalated=m.escalated,
                resolved_by_cleo=m.resolved_by_cleo,
            )
            for m in fill_months(starts, counts)
        ],
    )
