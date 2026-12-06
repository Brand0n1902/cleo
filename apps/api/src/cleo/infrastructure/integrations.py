"""tenant_apis: the company APIs Cléo's tools call. Secrets are stored encrypted with VAULT_KEY.

Every query filters by tenant and by deleted_at IS NULL; one active row per (tenant, tool).
"""

from uuid import UUID

from cryptography.fernet import Fernet
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cleo.application.integrations import TOOLS, ApiDefinition
from cleo.infrastructure.connectors.company_api import Endpoint
from cleo.infrastructure.models import TenantApi
from cleo.infrastructure.settings import get_settings


def _fernet() -> Fernet:
    return Fernet(get_settings().vault_key)


async def list_apis(session: AsyncSession, tenant_id: UUID) -> dict[str, TenantApi]:
    rows = await session.scalars(
        select(TenantApi).where(TenantApi.tenant_id == tenant_id, TenantApi.deleted_at.is_(None))
    )
    return {row.tool: row for row in rows}


async def tools_with_secret(session: AsyncSession, tenant_id: UUID) -> set[str]:
    return {
        tool for tool, row in (await list_apis(session, tenant_id)).items() if row.secret_ciphertext
    }


async def save_apis(session: AsyncSession, tenant_id: UUID, apis: list[ApiDefinition]) -> None:
    """Replace the API of each uploaded tool; other tools stay as they are."""
    current = await list_apis(session, tenant_id)
    fernet = _fernet()
    for api in apis:
        row = current.get(api.tool)
        if row is None:
            row = TenantApi(tenant_id=tenant_id, tool=api.tool, is_enabled=True)
            session.add(row)
        row.visibility = api.visibility
        row.definition = api.stored()
        if api.secret is not None:
            row.secret_ciphertext = fernet.encrypt(api.secret.encode())
    await session.flush()


async def find_api(session: AsyncSession, tenant_id: UUID, tool: str) -> TenantApi | None:
    row: TenantApi | None = await session.scalar(
        select(TenantApi).where(
            TenantApi.tenant_id == tenant_id,
            TenantApi.tool == tool,
            TenantApi.deleted_at.is_(None),
        )
    )
    return row


async def delete_api(session: AsyncSession, row: TenantApi) -> None:
    row.deleted_at = func.now()
    await session.flush()


async def load_endpoints(session: AsyncSession, tenant_id: UUID) -> dict[str, Endpoint]:
    """The enabled APIs of the company, ready to call (secrets decrypted only here)."""
    fernet = _fernet()
    endpoints: dict[str, Endpoint] = {}
    for tool, row in (await list_apis(session, tenant_id)).items():
        if not row.is_enabled or tool not in TOOLS:
            continue
        definition = row.definition
        auth = definition.get("auth", {})
        secret = fernet.decrypt(row.secret_ciphertext).decode() if row.secret_ciphertext else ""
        headers: dict[str, str] = {}
        if secret and auth.get("type") == "bearer":
            headers["Authorization"] = f"Bearer {secret}"
        elif secret and auth.get("header"):
            headers[auth["header"]] = secret
        endpoints[tool] = Endpoint(
            definition["method"], definition["url"], headers, definition["timeout_seconds"]
        )
    return endpoints
