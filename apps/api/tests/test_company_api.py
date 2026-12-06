import json
from collections.abc import Callable
from datetime import date

import httpx
import pytest

from cleo.application.errors import AgreementRejected, CompanyUnavailable, DebtNotFound
from cleo.domain.collections import AgreementRequest, CnaKind
from cleo.infrastructure.connectors.company_api import CompanyApiClient, Endpoint

DEBT = {
    "id": "D-1",
    "origin_entity": "Banco Andino Demo",
    "currency": "PEN",
    "status": "OVERDUE",
    "current_amount": "4850.75",
    "total_amount": "4850.75",
    "paid_amount": "0.00",
    "pending_amount": "4850.75",
    "negotiation": "ONLINE",
}
CAMPAIGN = {
    "id": "C-1",
    "debt_id": "D-1",
    "kind": "INSTALLMENTS",
    "description": "70 % de descuento",
    "discount_percent": "70",
    "currency": "PEN",
    "discounted_amount": "1455.23",
    "max_installments": 6,
    "valid_until": "2026-12-31",
}
AGREEMENT = {
    "id": "A-1",
    "debt_id": "D-1",
    "currency": "PEN",
    "amount": "1455.23",
    "installments": 6,
    "monthly_amount": "242.54",
    "last_installment_amount": "242.53",
    "first_payment_date": "2026-12-15",
}
REQUEST = AgreementRequest(
    debt_id="D-1", campaign_id="C-1", installments=6, first_payment_date=date(2026, 12, 15)
)

Handler = Callable[[httpx.Request], httpx.Response]


def client(handler: Handler) -> CompanyApiClient:
    return CompanyApiClient.standard(
        "http://company.test", "secret-key", transport=httpx.MockTransport(handler)
    )


def answer(status: int, body: object) -> Handler:
    return lambda request: httpx.Response(status, json=body)


async def test_reads_debts_sending_the_api_key() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=[DEBT])

    debts = await client(handler).list_debts("cust-1")

    assert debts[0].id == "D-1"
    assert seen[0].url.path == "/customers/cust-1/debts"
    assert seen[0].headers["X-Api-Key"] == "secret-key"


async def test_reads_campaigns() -> None:
    campaigns = await client(answer(200, [CAMPAIGN])).list_campaigns("cust-1", "D-1")

    assert campaigns[0].max_installments == 6


async def test_reads_cna_status() -> None:
    body = {"kind": "DUPLICATE", "stages": [{"name": "Pago pendiente", "reached_at": None}]}

    status = await client(answer(200, body)).get_cna_status("cust-1")

    assert status.kind is CnaKind.DUPLICATE


async def test_registers_an_agreement_with_the_idempotency_key() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201, json=AGREEMENT)

    agreement = await client(handler).register_agreement("cust-1", REQUEST, "key-123")

    assert agreement.monthly_amount == agreement.monthly_amount.__class__("242.54")
    assert seen[0].headers["Idempotency-Key"] == "key-123"
    assert json.loads(seen[0].content)["installments"] == 6


async def test_timeout_means_company_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("too slow", request=request)

    with pytest.raises(CompanyUnavailable):
        await client(handler).list_debts("cust-1")


async def test_server_error_means_company_unavailable() -> None:
    with pytest.raises(CompanyUnavailable):
        await client(answer(500, {"error": "boom"})).list_debts("cust-1")


async def test_debt_without_currency_means_company_unavailable() -> None:
    broken = {k: v for k, v in DEBT.items() if k != "currency"}

    with pytest.raises(CompanyUnavailable):
        await client(answer(200, [broken])).list_debts("cust-1")


async def test_unknown_debt_is_not_found() -> None:
    with pytest.raises(DebtNotFound):
        await client(answer(404, {"detail": "not found"})).list_campaigns("cust-1", "D-9")


@pytest.mark.parametrize("status", [409, 422])
async def test_business_rejection_keeps_the_company_message(status: int) -> None:
    body = {"detail": {"code": "campaign_expired", "message": "La campaña venció."}}

    with pytest.raises(AgreementRejected) as raised:
        await client(answer(status, body)).register_agreement("cust-1", REQUEST, "key-123")

    assert raised.value.code == "campaign_expired"
    assert raised.value.message == "La campaña venció."


async def test_failed_registration_is_not_retried() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(503, json={})

    with pytest.raises(CompanyUnavailable):
        await client(handler).register_agreement("cust-1", REQUEST, "key-123")

    assert len(calls) == 1


QUOTE = {
    "debt_id": "D-1",
    "campaign_id": "C-1",
    "currency": "PEN",
    "amount": "1455.23",
    "installments": 6,
    "monthly_amount": "242.54",
    "last_installment_amount": "242.53",
}


async def test_quotes_without_idempotency_key() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=QUOTE)

    quote = await client(handler).quote_agreement("cust-1", "D-1", "C-1", 6)

    assert str(quote.last_installment_amount) == "242.53"
    assert seen[0].url.path == "/customers/cust-1/agreements/quote"
    assert "Idempotency-Key" not in seen[0].headers


async def test_quote_rejection_keeps_the_company_message() -> None:
    body = {"detail": {"code": "invalid_installments", "message": "Hasta 6 cuotas."}}

    with pytest.raises(AgreementRejected) as raised:
        await client(answer(422, body)).quote_agreement("cust-1", "D-1", "C-1", 8)

    assert raised.value.message == "Hasta 6 cuotas."


async def test_quote_on_unknown_debt_is_not_found() -> None:
    with pytest.raises(DebtNotFound):
        await client(answer(404, {"detail": "not found"})).quote_agreement(
            "cust-1", "D-9", "C-1", 1
        )


async def test_quote_server_error_means_company_unavailable() -> None:
    with pytest.raises(CompanyUnavailable):
        await client(answer(500, {})).quote_agreement("cust-1", "D-1", "C-1", 6)


async def test_uses_the_configured_endpoint_with_encoded_values_and_bearer() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=[DEBT])

    endpoint = Endpoint(
        "GET",
        "https://api.empresa.example/clientes/{customer_ref}/deudas",
        {"Authorization": "Bearer tok"},
        3,
    )
    company = CompanyApiClient({"get_debts": endpoint}, httpx.MockTransport(handler))

    await company.list_debts("cust 1/../x")

    assert seen[0].url.host == "api.empresa.example"
    assert seen[0].url.raw_path == b"/clientes/cust%201%2F..%2Fx/deudas"
    assert seen[0].headers["Authorization"] == "Bearer tok"
    assert company.available_tools == {"get_debts"}


async def test_operation_without_a_configured_api_is_unavailable() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200)

    company = CompanyApiClient({}, httpx.MockTransport(handler))

    with pytest.raises(CompanyUnavailable):
        await company.get_cna_status("cust-1")
    assert calls == []
