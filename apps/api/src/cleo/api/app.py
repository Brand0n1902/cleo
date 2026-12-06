from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import anyio
from dotenv import load_dotenv
from fastapi import FastAPI

from cleo import privacy
from cleo.api.routers import (
    auth,
    chat,
    companies,
    dashboard,
    health,
    inbox,
    integrations,
    tenant_settings,
    users,
)
from cleo.infrastructure.checkpointer import open_checkpointer
from cleo.infrastructure.settings import ENV_FILE, get_settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Load spaCy and Presidio now, not on the first customer message.
    await anyio.to_thread.run_sync(privacy.warm_up)
    async with open_checkpointer() as checkpointer:
        app.state.checkpointer = checkpointer
        yield


def create_app() -> FastAPI:
    # LangChain and LangSmith read their keys from os.environ, not from Settings.
    load_dotenv(ENV_FILE)
    app = FastAPI(title="Cléo API", version="0.1.0", lifespan=lifespan)
    app.include_router(health.router, prefix="/api", tags=["health"])
    app.include_router(auth.router, prefix="/api/platform", tags=["platform"])
    app.include_router(tenant_settings.router, prefix="/api/platform", tags=["platform"])
    app.include_router(integrations.router, prefix="/api/platform", tags=["platform"])
    app.include_router(dashboard.router, prefix="/api/platform", tags=["platform"])
    app.include_router(users.router, prefix="/api/platform", tags=["platform"])
    app.include_router(companies.router, prefix="/api/platform", tags=["platform"])
    app.include_router(inbox.router, prefix="/api/platform/inbox", tags=["inbox"])
    app.include_router(chat.router, prefix="/api/chat", tags=["chat"])
    app.add_middleware(
        chat.ChatCorsMiddleware,
        allow_origins=get_settings().chat_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    return app


app = create_app()
