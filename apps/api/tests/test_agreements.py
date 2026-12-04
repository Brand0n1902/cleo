from datetime import date

import pytest

from cleo.application.agreements import idempotency_key, quote_agreement, register_agreement
from cleo.application.errors import AgreementRejected, DebtNotFound
from cleo.domain.collections import AgreementRequest
from cleo.infrastructure.connectors.in_memory import InMemoryCompany
from tests.factories import debt

REQUEST = AgreementRequest(
    debt_id="D-1", campaign_id="C-1", installments=6, first_payment_date=date(2026, 12, 15)
)


async def test_registers_an_agreement_for_the_customer_debt() -> None:
    company = InMemoryCompany(debts={"cust-1": [debt("D-1")]})

    agreement = await register_agreement("cust-1", REQUEST, company, company)

    assert agreement.debt_id == "D-1"
    assert agreement.installments == 6


async def test_someone_else_debt_is_not_sent_to_the_company() -> None:
    company = InMemoryCompany(debts={"cust-1": [debt("D-1")], "cust-2": [debt("D-9")]})

    with pytest.raises(DebtNotFound):
        await register_agreement(
            "cust-1", REQUEST.model_copy(update={"debt_id": "D-9"}), company, company
        )

    assert company.registration_calls == []


async def test_retrying_the_same_agreement_returns_the_same_one() -> None:
    company = InMemoryCompany(debts={"cust-1": [debt("D-1")]})

    first = await register_agreement("cust-1", REQUEST, company, company)
    second = await register_agreement("cust-1", REQUEST, company, company)

    keys = {key for _, _, key in company.registration_calls}
    assert len(keys) == 1
    assert first == second


def test_different_installments_give_a_different_key() -> None:
    other = REQUEST.model_copy(update={"installments": 3})

    assert idempotency_key("cust-1", REQUEST) != idempotency_key("cust-1", other)


async def test_company_rejection_is_passed_through_unchanged() -> None:
    company = InMemoryCompany(
        debts={"cust-1": [debt("D-1")]},
        rejection=AgreementRejected("campaign_expired", "La campaña venció ayer."),
    )

    with pytest.raises(AgreementRejected) as raised:
        await register_agreement("cust-1", REQUEST, company, company)

    assert raised.value.message == "La campaña venció ayer."


async def test_quotes_before_negotiating() -> None:
    company = InMemoryCompany(debts={"cust-1": [debt("D-1")]})

    quote = await quote_agreement("cust-1", "D-1", "C-1", 6, company, company)

    assert quote.installments == 6
    assert quote.monthly_amount * 5 + quote.last_installment_amount == quote.amount
    assert company.registration_calls == []


async def test_quote_for_someone_else_debt_is_not_sent() -> None:
    company = InMemoryCompany(
        debts={"cust-1": [debt("D-1")], "cust-2": [debt("D-9")]},
        rejection=AgreementRejected("should_not_be_called", "x"),
    )

    with pytest.raises(DebtNotFound):
        await quote_agreement("cust-1", "D-9", "C-1", 6, company, company)


async def test_quote_rejection_is_passed_through() -> None:
    company = InMemoryCompany(
        debts={"cust-1": [debt("D-1")]},
        rejection=AgreementRejected(
            "invalid_installments", "Esta campaña permite hasta 6 cuota(s)."
        ),
    )

    with pytest.raises(AgreementRejected) as raised:
        await quote_agreement("cust-1", "D-1", "C-1", 8, company, company)

    assert raised.value.code == "invalid_installments"
