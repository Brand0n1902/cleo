"""A company kept in memory, with the same interface as the HTTP connector. Used by tests."""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from cleo.application.errors import DebtNotFound
from cleo.domain.collections import (
    Agreement,
    AgreementQuote,
    AgreementRequest,
    Campaign,
    CnaStatus,
    Currency,
    Debt,
)

CENT = Decimal("0.01")


def split_installments(amount: Decimal, installments: int) -> tuple[Decimal, Decimal]:
    monthly = (amount / installments).quantize(CENT, ROUND_HALF_UP)
    return monthly, amount - monthly * (installments - 1)


@dataclass
class InMemoryCompany:
    debts: dict[str, list[Debt]] = field(default_factory=dict)
    campaigns: dict[str, list[Campaign]] = field(default_factory=dict)
    cna: dict[str, CnaStatus] = field(default_factory=dict)
    agreements: dict[str, Agreement] = field(default_factory=dict)
    registration_calls: list[tuple[str, AgreementRequest, str]] = field(default_factory=list)
    rejection: Exception | None = None

    async def list_debts(self, customer_ref: str) -> list[Debt]:
        return list(self.debts.get(customer_ref, []))

    async def list_campaigns(self, customer_ref: str, debt_id: str) -> list[Campaign]:
        if debt_id not in {debt.id for debt in self.debts.get(customer_ref, [])}:
            raise DebtNotFound(debt_id)
        return list(self.campaigns.get(debt_id, []))

    async def get_cna_status(self, customer_ref: str) -> CnaStatus:
        return self.cna.get(customer_ref, CnaStatus(kind=None))

    async def quote_agreement(
        self, customer_ref: str, debt_id: str, campaign_id: str, installments: int
    ) -> AgreementQuote:
        if self.rejection is not None:
            raise self.rejection
        monthly, last = split_installments(Decimal("1000.00"), installments)
        return AgreementQuote(
            debt_id=debt_id,
            campaign_id=campaign_id,
            currency=Currency.PEN,
            amount=Decimal("1000.00"),
            installments=installments,
            monthly_amount=monthly,
            last_installment_amount=last,
        )

    async def register_agreement(
        self, customer_ref: str, request: AgreementRequest, idempotency_key: str
    ) -> Agreement:
        self.registration_calls.append((customer_ref, request, idempotency_key))
        if self.rejection is not None:
            raise self.rejection
        if idempotency_key not in self.agreements:
            self.agreements[idempotency_key] = Agreement(
                id=f"A-{len(self.agreements) + 1}",
                debt_id=request.debt_id,
                currency=Currency.PEN,
                amount=Decimal("1000.00"),
                installments=request.installments,
                monthly_amount=split_installments(Decimal("1000.00"), request.installments)[0],
                last_installment_amount=split_installments(
                    Decimal("1000.00"), request.installments
                )[1],
                first_payment_date=request.first_payment_date,
            )
        return self.agreements[idempotency_key]
