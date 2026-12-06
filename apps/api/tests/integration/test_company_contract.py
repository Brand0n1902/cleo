"""Cléo against the real Cobranzas Demo API (docker compose up). Skipped when it is not set."""

import os
from datetime import date, timedelta

import pytest

from cleo.application.agreements import quote_agreement, register_agreement
from cleo.application.customer_data import get_campaigns, get_cna_status, get_debts
from cleo.application.errors import AgreementRejected
from cleo.domain.collections import AgreementRequest, CnaKind, Currency, DebtStatus
from cleo.infrastructure.connectors.company_api import CompanyApiClient

URL = os.environ.get("COBRANZAS_DEMO_API_URL")
pytestmark = pytest.mark.skipif(not URL, reason="COBRANZAS_DEMO_API_URL is not set")

WITH_CAMPAIGN = "3f2a6c1e-0001-4a8b-9c10-000000000001"
TWO_DEBTS = "3f2a6c1e-0002-4a8b-9c10-000000000002"
JUDICIAL = "3f2a6c1e-0003-4a8b-9c10-000000000003"
PAID_WITH_CNA = "3f2a6c1e-0004-4a8b-9c10-000000000004"


@pytest.fixture
def company() -> CompanyApiClient:
    assert URL is not None
    return CompanyApiClient.standard(URL, os.environ.get("COBRANZAS_DEMO_API_KEY", ""))


async def test_reads_debts_campaigns_and_cna(company: CompanyApiClient) -> None:
    debts = await get_debts(TWO_DEBTS, company)
    campaigns = await get_campaigns(TWO_DEBTS, "OP-200561", company, company)
    cna = await get_cna_status(PAID_WITH_CNA, company)

    assert {d.currency for d in debts} == {Currency.PEN, Currency.USD}
    assert campaigns[0].currency is Currency.USD
    assert cna.kind is CnaKind.DUPLICATE


async def test_registers_once_and_replays_idempotently(company: CompanyApiClient) -> None:
    request = AgreementRequest(
        debt_id="OP-100234",
        campaign_id="CMP-1002",
        installments=6,
        first_payment_date=date.today() + timedelta(days=10),
    )

    quoted = await quote_agreement(WITH_CAMPAIGN, "OP-100234", "CMP-1002", 6, company, company)
    first = await register_agreement(WITH_CAMPAIGN, request, company, company)
    again = await register_agreement(WITH_CAMPAIGN, request, company, company)

    assert first == again
    assert (first.monthly_amount, first.last_installment_amount) == (
        quoted.monthly_amount,
        quoted.last_installment_amount,
    )
    debts = await get_debts(WITH_CAMPAIGN, company)
    assert debts[0].status is DebtStatus.IN_AGREEMENT


async def test_company_rejection_reaches_cleo(company: CompanyApiClient) -> None:
    request = AgreementRequest(
        debt_id="OP-300077",
        campaign_id="CMP-1002",
        installments=1,
        first_payment_date=date.today() + timedelta(days=5),
    )

    with pytest.raises(AgreementRejected) as raised:
        await register_agreement(JUDICIAL, request, company, company)

    assert raised.value.code == "debt_judicial"
