"""«Integraciones»: the company APIs Cléo's tools call (OWNER, ADMIN). Secrets never leave."""

from dataclasses import asdict
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from cleo.api.deps import DbSession, TenantScope, require_roles
from cleo.application.integrations import TOOLS, InvalidUpload, parse_upload, template
from cleo.infrastructure import integrations as store
from cleo.infrastructure.models import TenantApi
from cleo.infrastructure.settings import get_settings

router = APIRouter(dependencies=[Depends(require_roles("OWNER", "ADMIN"))])

NOT_CONFIGURED = "Esa tool no tiene una API configurada."


class ApiOut(BaseModel):
    visibility: str
    method: str
    url: str
    auth_type: str
    auth_header: str | None
    timeout_seconds: float
    is_enabled: bool
    has_secret: bool
    modified_at: datetime


class ToolOut(BaseModel):
    tool: str
    label: str
    api: ApiOut | None


class Toggle(BaseModel):
    is_enabled: bool


class Saved(BaseModel):
    saved: list[str]


def _api(row: TenantApi) -> ApiOut:
    definition = row.definition
    return ApiOut(
        visibility=row.visibility,
        method=definition["method"],
        url=definition["url"],
        auth_type=definition["auth"]["type"],
        auth_header=definition["auth"].get("header"),
        timeout_seconds=definition["timeout_seconds"],
        is_enabled=row.is_enabled,
        has_secret=row.secret_ciphertext is not None,
        modified_at=row.modified_at,
    )


@router.get("/integrations")
async def list_integrations(session: DbSession, tenant_id: TenantScope) -> list[ToolOut]:
    rows = await store.list_apis(session, tenant_id)
    return [
        ToolOut(tool=tool, label=spec.label, api=_api(rows[tool]) if tool in rows else None)
        for tool, spec in TOOLS.items()
    ]


@router.get("/integrations/template")
async def download_template() -> dict[str, Any]:
    return template()


@router.post(
    "/integrations/upload",
    response_model=Saved,
    responses={422: {"description": "detail en español y errors por elemento"}},
)
async def upload(
    raw: Annotated[Any, Body()], session: DbSession, tenant_id: TenantScope
) -> Saved | JSONResponse:
    try:
        apis, errors = parse_upload(
            raw,
            await store.tools_with_secret(session, tenant_id),
            get_settings().company_api_allow_http,
        )
    except InvalidUpload as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, error.message) from None
    if errors:
        count = len(errors)
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "detail": f"No se guardó nada: {count} API{'s' if count > 1 else ''} "
                f"con errores. Corrígelas y vuelve a subir el archivo.",
                "errors": [asdict(error) for error in errors],
            },
        )
    await store.save_apis(session, tenant_id, apis)
    await session.commit()
    return Saved(saved=[api.tool for api in apis])


@router.patch("/integrations/{tool}")
async def toggle(tool: str, body: Toggle, session: DbSession, tenant_id: TenantScope) -> ApiOut:
    row = await _find(session, tenant_id, tool)
    row.is_enabled = body.is_enabled
    await session.flush()
    await session.refresh(row)
    await session.commit()
    return _api(row)


@router.delete("/integrations/{tool}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(tool: str, session: DbSession, tenant_id: TenantScope) -> None:
    await store.delete_api(session, await _find(session, tenant_id, tool))
    await session.commit()


async def _find(session: DbSession, tenant_id: UUID, tool: str) -> TenantApi:
    row = await store.find_api(session, tenant_id, tool)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_CONFIGURED)
    return row
