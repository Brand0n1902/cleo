from cleo.application.ports import AgreementGateway, CampaignSource, CnaSource, DebtSource
from cleo.infrastructure.connectors.company_api import CompanyApiClient
from cleo.infrastructure.connectors.in_memory import InMemoryCompany


def test_both_adapters_satisfy_every_port() -> None:
    # Assignments are checked by mypy: each fails type-checking if a port is not satisfied.
    for company in (InMemoryCompany(), CompanyApiClient.standard("http://company.test", "key")):
        debts: DebtSource = company
        campaigns: CampaignSource = company
        gateway: AgreementGateway = company
        cna: CnaSource = company
        assert all(port is company for port in (debts, campaigns, gateway, cna))
