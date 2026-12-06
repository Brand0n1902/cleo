import asyncio
import logging
from collections.abc import Callable, Coroutine
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel

from cleo.infrastructure.db import ping_database

logger = logging.getLogger(__name__)

router = APIRouter()

# Internal deadline below the 3 s promised by the spec, leaving room to build the response.
DATABASE_TIMEOUT_SECONDS = 2.5


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]


def get_database_check() -> Callable[[], Coroutine[Any, Any, None]]:
    return ping_database


# Cancelled checks still running their cleanup; kept so they are not garbage-collected.
_abandoned_checks: set[asyncio.Task[None]] = set()


async def run_with_deadline(check: Coroutine[Any, Any, None], seconds: float) -> None:
    """Await the check, but give up after `seconds` without waiting for its cleanup.

    asyncio.wait_for would also wait for the cancelled connection to close, and against
    a database that accepts the connection but never answers, that close hangs too.
    """
    task = asyncio.ensure_future(check)
    done, _ = await asyncio.wait({task}, timeout=seconds)
    if task in done:
        task.result()
        return
    task.cancel()
    _abandoned_checks.add(task)
    task.add_done_callback(_abandoned_checks.discard)
    raise TimeoutError


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={503: {"model": HealthResponse}},
)
async def health(
    response: Response,
    check_database: Annotated[Callable[[], Coroutine[Any, Any, None]], Depends(get_database_check)],
) -> HealthResponse:
    try:
        await run_with_deadline(check_database(), DATABASE_TIMEOUT_SECONDS)
    except Exception:
        # Details go to the log only: the response must not expose hosts or credentials.
        logger.exception("Database health check failed")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return HealthResponse(status="degraded", database="unavailable")
    return HealthResponse(status="ok", database="ok")
