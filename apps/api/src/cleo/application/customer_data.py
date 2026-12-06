"""Read a customer's data from the company, applying Cléo's rules."""

from datetime import date

from cleo.application.errors import DebtNotFound
from cleo.application.ports import CampaignSource, CnaSource, DebtSource
from cleo.domain.collections import Campaign, CnaStatus, Debt


async def get_debts(customer_ref: str, debts: DebtSource) -> list[Debt]:
    return await debts.list_debts(customer_ref)


async def get_campaigns(
    customer_ref: str,
    debt_id: str,
    debts: DebtSource,
    campaigns: CampaignSource,
    today: date | None = None,
) -> list[Campaign]:
    # Rule C2: the debt must be one of this customer's, whatever the company would answer.
    await ensure_debt_belongs_to_customer(customer_ref, debt_id, debts)
    # Rule C7: only active campaigns, even if the company sends expired ones.
    reference_day = today or date.today()
    return [
        campaign
        for campaign in await campaigns.list_campaigns(customer_ref, debt_id)
        if campaign.is_active(reference_day)
    ]


async def get_cna_status(customer_ref: str, cna: CnaSource) -> CnaStatus:
    return await cna.get_cna_status(customer_ref)


async def ensure_debt_belongs_to_customer(
    customer_ref: str, debt_id: str, debts: DebtSource
) -> Debt:
    for debt in await debts.list_debts(customer_ref):
        if debt.id == debt_id:
            return debt
    raise DebtNotFound(debt_id)
