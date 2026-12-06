from datetime import UTC, date, datetime, timedelta
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient

from main import (
    EXPIRED_CAMPAIGN,
    JUDICIAL,
    NEEDS_ADVISOR,
    PAID_WITH_CNA,
    TWO_DEBTS,
    WITH_CAMPAIGN,
    create_app,
)

TODAY = date(2026, 12, 4)
KEY = {"X-Api-Key": "test-key"}
SECRET = "test-identity-secret-0123456789abcdef"
WEB = "http://localhost:8090"


@pytest.fixture
def api() -> TestClient:
    return TestClient(create_app(api_key="test-key", identity_secret=SECRET, today=TODAY))


def register(api: TestClient, customer: str, key: str = "k-1", **changes: Any) -> Any:
    body = {
        "debt_id": "OP-100234",
        "campaign_id": "CMP-1002",
        "installments": 6,
        "first_payment_date": (TODAY + timedelta(days=10)).isoformat(),
        **changes,
    }
    return api.post(
        f"/customers/{customer}/agreements", json=body, headers={**KEY, "Idempotency-Key": key}
    )


def test_requires_the_api_key(api: TestClient) -> None:
    assert api.get(f"/customers/{WITH_CAMPAIGN}/debts").status_code == 401
    wrong = {"X-Api-Key": "wrong"}
    assert api.get(f"/customers/{WITH_CAMPAIGN}/debts", headers=wrong).status_code == 401


def test_lists_debts_with_cleo_fields(api: TestClient) -> None:
    debts = api.get(f"/customers/{TWO_DEBTS}/debts", headers=KEY).json()

    assert [d["id"] for d in debts] == ["OP-200118", "OP-200561"]
    assert debts[1]["currency"] == "USD"
    assert set(debts[0]) == {
        "id",
        "origin_entity",
        "currency",
        "status",
        "current_amount",
        "total_amount",
        "paid_amount",
        "pending_amount",
        "negotiation",
    }


def test_unknown_customer_is_404(api: TestClient) -> None:
    assert api.get("/customers/unknown/debts", headers=KEY).status_code == 404


def test_lists_only_active_campaigns(api: TestClient) -> None:
    active = api.get(f"/customers/{WITH_CAMPAIGN}/debts/OP-100234/campaigns", headers=KEY).json()
    expired = api.get(
        f"/customers/{EXPIRED_CAMPAIGN}/debts/OP-600905/campaigns", headers=KEY
    ).json()

    assert {c["id"] for c in active} == {"CMP-1001", "CMP-1002"}
    assert all(date.fromisoformat(c["valid_until"]) > TODAY for c in active)
    assert expired == []


def test_campaigns_of_another_customer_debt_are_404(api: TestClient) -> None:
    url = f"/customers/{WITH_CAMPAIGN}/debts/OP-200561/campaigns"
    assert api.get(url, headers=KEY).status_code == 404


def test_cna_duplicate_pending_and_empty(api: TestClient) -> None:
    cna = api.get(f"/customers/{PAID_WITH_CNA}/cna", headers=KEY).json()
    empty = api.get(f"/customers/{WITH_CAMPAIGN}/cna", headers=KEY).json()

    assert cna["kind"] == "DUPLICATE"
    assert cna["payment"]["amount"] == "50.00"
    assert empty["kind"] is None


def test_valid_agreement_is_created_and_debt_moves_to_agreement(api: TestClient) -> None:
    response = register(api, WITH_CAMPAIGN)

    assert response.status_code == 201
    assert response.json()["monthly_amount"] == "242.54"
    debt = api.get(f"/customers/{WITH_CAMPAIGN}/debts", headers=KEY).json()[0]
    assert debt["status"] == "IN_AGREEMENT"
    assert debt["total_amount"] == "1455.23"


def test_same_idempotency_key_returns_the_same_agreement(api: TestClient) -> None:
    first = register(api, WITH_CAMPAIGN, key="same")
    second = register(api, WITH_CAMPAIGN, key="same")

    assert first.json() == second.json()
    assert second.status_code == 200


def test_idempotency_key_is_required(api: TestClient) -> None:
    response = api.post(f"/customers/{WITH_CAMPAIGN}/agreements", json={}, headers=KEY)
    assert response.status_code in (400, 422)


@pytest.mark.parametrize(
    ("customer", "changes", "status", "code"),
    [
        (WITH_CAMPAIGN, {"installments": 8}, 422, "invalid_installments"),
        (WITH_CAMPAIGN, {"installments": 0}, 422, "invalid_installments"),
        (
            WITH_CAMPAIGN,
            {"campaign_id": "CMP-1001", "installments": 2},
            422,
            "invalid_installments",
        ),
        (
            WITH_CAMPAIGN,
            {"first_payment_date": (TODAY - timedelta(days=1)).isoformat()},
            422,
            "invalid_payment_date",
        ),
        (
            WITH_CAMPAIGN,
            {"first_payment_date": (TODAY + timedelta(days=31)).isoformat()},
            422,
            "invalid_payment_date",
        ),
        (WITH_CAMPAIGN, {"campaign_id": "CMP-9999"}, 422, "campaign_not_found"),
        (TWO_DEBTS, {"debt_id": "OP-200118", "campaign_id": "CMP-2001"}, 409, "agreement_exists"),
        (JUDICIAL, {"debt_id": "OP-300077"}, 409, "debt_judicial"),
        (PAID_WITH_CNA, {"debt_id": "OP-400310"}, 409, "debt_paid"),
        (
            NEEDS_ADVISOR,
            {"debt_id": "OP-500642", "campaign_id": "CMP-5001"},
            409,
            "requires_advisor",
        ),
        (
            EXPIRED_CAMPAIGN,
            {"debt_id": "OP-600905", "campaign_id": "CMP-6001", "installments": 1},
            409,
            "campaign_expired",
        ),
    ],
)
def test_company_rejects_invalid_agreements(
    api: TestClient, customer: str, changes: dict[str, Any], status: int, code: str
) -> None:
    response = register(api, customer, **changes)

    assert response.status_code == status
    assert response.json()["detail"]["code"] == code
    assert response.json()["detail"]["message"]


def test_dates_are_relative_to_startup() -> None:
    other_day = date(2027, 6, 1)
    api = TestClient(create_app(api_key="test-key", identity_secret=SECRET, today=other_day))

    active = api.get(f"/customers/{WITH_CAMPAIGN}/debts/OP-100234/campaigns", headers=KEY).json()

    assert active and all(date.fromisoformat(c["valid_until"]) > other_day for c in active)


def quote(api: TestClient, customer: str = WITH_CAMPAIGN, **changes: Any) -> Any:
    body = {"debt_id": "OP-100234", "campaign_id": "CMP-1002", "installments": 6, **changes}
    return api.post(f"/customers/{customer}/agreements/quote", json=body, headers=KEY)


def test_campaigns_carry_their_discount_percent(api: TestClient) -> None:
    campaigns = api.get(f"/customers/{WITH_CAMPAIGN}/debts/OP-100234/campaigns", headers=KEY).json()

    assert {c["id"]: c["discount_percent"] for c in campaigns} == {
        "CMP-1001": "75",
        "CMP-1002": "70",
    }


def test_quote_in_six_installments(api: TestClient) -> None:
    response = quote(api)

    assert response.status_code == 200
    body = response.json()
    assert (body["monthly_amount"], body["last_installment_amount"]) == ("242.54", "242.53")


def test_quote_lump_sum(api: TestClient) -> None:
    body = quote(api, campaign_id="CMP-1001", installments=1).json()

    assert body["monthly_amount"] == body["amount"] == "1212.69"


def test_quote_rejects_too_many_installments(api: TestClient) -> None:
    response = quote(api, installments=8)

    assert response.status_code == 422
    assert "hasta 6" in response.json()["detail"]["message"]


def test_quote_does_not_change_the_debt(api: TestClient) -> None:
    quote(api)

    debt = api.get(f"/customers/{WITH_CAMPAIGN}/debts", headers=KEY).json()[0]
    assert debt["status"] == "OVERDUE"


def test_registration_matches_the_quote(api: TestClient) -> None:
    quoted = quote(api).json()
    registered = register(api, WITH_CAMPAIGN).json()

    assert registered["monthly_amount"] == quoted["monthly_amount"]
    assert registered["last_installment_amount"] == quoted["last_installment_amount"]


def test_quote_on_judicial_debt_is_rejected(api: TestClient) -> None:
    response = quote(api, customer=JUDICIAL, debt_id="OP-300077")

    assert response.json()["detail"]["code"] == "debt_judicial"


def test_issues_a_15_minute_identity_token(api: TestClient) -> None:
    response = api.post("/cleo/token", json={"customer_ref": WITH_CAMPAIGN})

    assert response.status_code == 200
    claims = jwt.decode(response.json()["token"], SECRET, algorithms=["HS256"])
    assert claims["tenant"] == "cobranzas-demo"
    assert claims["customer_ref"] == WITH_CAMPAIGN
    expires_in = datetime.fromtimestamp(claims["exp"], UTC) - datetime.now(UTC)
    assert timedelta(minutes=14) < expires_in <= timedelta(minutes=15)


def test_identity_token_is_not_issued_for_unknown_customers(api: TestClient) -> None:
    response = api.post("/cleo/token", json={"customer_ref": "unknown"})

    assert response.status_code == 404
    assert "token" not in response.json()


def test_identity_token_is_signed_with_the_company_secret(api: TestClient) -> None:
    token = api.post("/cleo/token", json={"customer_ref": WITH_CAMPAIGN}).json()["token"]

    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(token, "another-secret-0123456789abcdef0123", algorithms=["HS256"])


def test_allows_the_demo_web_origin_only(api: TestClient) -> None:
    preflight = {"Access-Control-Request-Method": "POST"}
    allowed = api.options("/cleo/token", headers={"Origin": WEB, **preflight})
    other = api.options("/cleo/token", headers={"Origin": "http://evil.example", **preflight})

    assert allowed.headers["access-control-allow-origin"] == WEB
    assert "access-control-allow-origin" not in other.headers
