from sqlalchemy.ext.asyncio import AsyncSession

from cleo.domain.tenant import Tenant
from cleo.infrastructure.connectors.company_api import CompanyApiClient
from cleo.infrastructure.integrations import load_endpoints


async def build_company_client(session: AsyncSession, tenant: Tenant) -> CompanyApiClient:
    """The client the tools and the platform use to reach this company's APIs.

    Built from the company's enabled tenant_apis. An operation whose API is missing or disabled
    raises CompanyUnavailable, so Cléo falls back instead of guessing.
    """
    return CompanyApiClient(await load_endpoints(session, tenant.id))
