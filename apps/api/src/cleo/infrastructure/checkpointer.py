"""LangGraph's checkpointer in Postgres: the agent's state per thread_id.

A pending agreement confirmation is kept here, so the customer's "sí" in the next message
(or after a restart) resumes the same paused run.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from cleo.infrastructure.settings import get_settings


def psycopg_url(database_url: str) -> str:
    """SQLAlchemy's 'postgresql+psycopg://' URL as the plain 'postgresql://' psycopg expects."""
    return database_url.replace("postgresql+psycopg://", "postgresql://", 1)


@asynccontextmanager
async def open_checkpointer() -> AsyncIterator[AsyncPostgresSaver]:
    """Open the saver and create its tables.

    The tables belong to LangGraph and setup() manages their version, so they live outside
    Alembic.
    """
    url = psycopg_url(get_settings().database_url)
    async with AsyncPostgresSaver.from_conn_string(url) as saver:
        await saver.setup()
        yield saver
