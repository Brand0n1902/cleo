from datetime import date

import pytest
from pydantic import ValidationError

from cleo.domain.collections import Campaign, Debt

DEBT = {
    "id": "D-1",
    "origin_entity": "Banco Andino Demo",
    "currency": "PEN",
    "status": "OVERDUE",
    "current_amount": "4850.75",
    "total_amount": "4850.75",
    "paid_amount": "0",
    "pending_amount": "4850.75",
    "negotiation": "ONLINE",
}


def test_debt_amounts_are_exact_decimals() -> None:
    debt = Debt.model_validate(DEBT)

    assert str(debt.current_amount) == "4850.75"


def test_debt_without_currency_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Debt.model_validate({k: v for k, v in DEBT.items() if k != "currency"})


def test_debt_with_non_numeric_amount_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Debt.model_validate({**DEBT, "current_amount": "mucho"})


def test_campaign_is_active_until_its_last_day() -> None:
    campaign = Campaign.model_validate(
        {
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
    )

    assert campaign.is_active(date(2026, 12, 31))
    assert not campaign.is_active(date(2027, 1, 1))
