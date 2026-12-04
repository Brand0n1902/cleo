"""Register a payment agreement with the company, without duplicates."""

import hashlib

from cleo.application.customer_data import ensure_debt_belongs_to_customer
from cleo.application.ports import AgreementGateway, DebtSource
from cleo.domain.collections import Agreement, AgreementQuote, AgreementRequest


async def quote_agreement(
    customer_ref: str,
    debt_id: str,
    campaign_id: str,
    installments: int,
    debts: DebtSource,
    gateway: AgreementGateway,
) -> AgreementQuote:
    """What the customer would pay with this campaign, before negotiating (rule C6: the company
    calculates the amounts, never the LLM)."""
    await ensure_debt_belongs_to_customer(customer_ref, debt_id, debts)
    return await gateway.quote_agreement(customer_ref, debt_id, campaign_id, installments)


async def register_agreement(
    customer_ref: str,
    request: AgreementRequest,
    debts: DebtSource,
    gateway: AgreementGateway,
) -> Agreement:
    # Rule C2: never send a registration for a debt that is not this customer's.
    await ensure_debt_belongs_to_customer(customer_ref, request.debt_id, debts)
    # Rule C10: the company validates and may raise AgreementRejected; Cléo does not reinterpret.
    return await gateway.register_agreement(
        customer_ref, request, idempotency_key(customer_ref, request)
    )


def idempotency_key(customer_ref: str, request: AgreementRequest) -> str:
    """Same customer and same data always give the same key (rule C9)."""
    raw = "|".join(
        (
            customer_ref,
            request.debt_id,
            request.campaign_id,
            str(request.installments),
            request.first_payment_date.isoformat(),
        )
    )
    return hashlib.sha256(raw.encode()).hexdigest()
