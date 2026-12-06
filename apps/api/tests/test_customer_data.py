from datetime import date, timedelta
from decimal import Decimal

import pytest

from cleo.application.customer_data import get_campaigns, get_cna_status, get_debts
from cleo.application.errors import DebtNotFound
from cleo.domain.collections import CnaKind, CnaPayment, CnaStage, CnaStatus, Currency
from cleo.infrastructure.connectors.in_memory import InMemoryCompany
from tests.factories import campaign, debt

TODAY = date(2026, 12, 4)


async def test_returns_the_customer_debts() -> None:
    company = InMemoryCompany(debts={"cust-1": [debt("D-1"), debt("D-2", Currency.USD)]})

    debts = await get_debts("cust-1", company)

    assert [d.id for d in debts] == ["D-1", "D-2"]
    assert debts[1].currency is Currency.USD


async def test_customer_without_debts_gets_an_empty_list() -> None:
    assert await get_debts("cust-without-debts", InMemoryCompany()) == []


async def test_campaigns_of_someone_else_debt_are_not_found() -> None:
    company = InMemoryCompany(
        debts={"cust-1": [debt("D-1")], "cust-2": [debt("D-9")]},
        campaigns={"D-9": [campaign("C-9", "D-9")]},
    )

    with pytest.raises(DebtNotFound):
        await get_campaigns("cust-1", "D-9", company, company, today=TODAY)


async def test_expired_campaigns_are_filtered_out() -> None:
    company = InMemoryCompany(
        debts={"cust-1": [debt("D-1")]},
        campaigns={
            "D-1": [
                campaign("C-active", valid_until=TODAY + timedelta(days=10)),
                campaign("C-expired", valid_until=TODAY - timedelta(days=1)),
            ]
        },
    )

    campaigns = await get_campaigns("cust-1", "D-1", company, company, today=TODAY)

    assert [c.id for c in campaigns] == ["C-active"]


async def test_cna_duplicate_pending_payment() -> None:
    status = CnaStatus(
        kind=CnaKind.DUPLICATE,
        stages=(CnaStage(name="Pago pendiente", reached_at=TODAY),),
        delivery_channel="EMAIL",
        payment=CnaPayment(currency=Currency.PEN, amount=Decimal("50.00"), code="CN0001"),
    )
    company = InMemoryCompany(cna={"cust-1": status})

    result = await get_cna_status("cust-1", company)

    assert result.kind is CnaKind.DUPLICATE
    assert result.payment is not None and result.payment.amount == Decimal("50.00")


async def test_customer_without_cna_gets_an_empty_status() -> None:
    result = await get_cna_status("cust-1", InMemoryCompany())

    assert result.kind is None
    assert result.stages == ()
