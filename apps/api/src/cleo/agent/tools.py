"""The tools of the CLIENTE agent: thin wrappers over application/ that the LLM can call.

The customer comes from the signed token through ToolRuntime, which the LLM never sees, so the
model cannot ask for another customer's data (rule C1).
"""

import json
from dataclasses import dataclass
from datetime import date
from typing import Any

from langchain.tools import ToolRuntime, tool
from langchain_core.tools import BaseTool
from pydantic import BaseModel

from cleo.application import agreements, customer_data
from cleo.application.errors import AgreementRejected, DebtNotFound
from cleo.application.ports import AgreementGateway, CampaignSource, CnaSource, DebtSource
from cleo.application.replies import money
from cleo.domain.collections import AgreementRequest, Currency


@dataclass(frozen=True)
class ClientContext:
    """What every tool needs for one turn. The real connector fills the four ports.

    Tools take ToolRuntime[Any] because pydantic cannot build a validator for Protocol fields;
    each tool annotates runtime.context as ClientContext instead.
    """

    customer_ref: str
    debts: DebtSource
    campaigns: CampaignSource
    agreements: AgreementGateway
    cna: CnaSource
    today: date  # in the company's time zone, not the server's (UTC in Docker)


def _to_json(data: BaseModel | list[BaseModel]) -> str:
    # Amounts travel as text so the model copies them instead of calculating (rule C6).
    if isinstance(data, list):
        return json.dumps([_formatted(item.model_dump()) for item in data], ensure_ascii=False)
    return json.dumps(_formatted(data.model_dump()), ensure_ascii=False)


def _formatted(value: Any) -> Any:
    """Every *_amount as 'S/ 1,455.23', the summary's format, so the model copies it as is."""
    if isinstance(value, dict):
        currency = value.get("currency")
        return {
            key: money(currency, item)
            if isinstance(currency, Currency) and key.endswith("amount")
            else _formatted(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_formatted(item) for item in value]
    return value if isinstance(value, (str, int, float, bool, type(None))) else str(value)


def _debt_not_found(error: DebtNotFound) -> str:
    return f"Debt {error.debt_id} is not one of this customer's debts. Use get_debts to see them."


def _rejected(error: AgreementRejected) -> str:
    return f"The company rejected it ({error.code}): {error.message}"


@tool
async def get_debts(runtime: ToolRuntime[Any]) -> str:
    """List the customer's debts with their amounts, currency and status. Use it before talking
    about any debt or amount.

    status: OVERDUE (unpaid), IN_AGREEMENT (already has a registered agreement), PAID, JUDICIAL.
    negotiation: ONLINE (can be negotiated here), ADVISOR (only with a person), NONE (cannot be
    negotiated now)."""
    ctx: ClientContext = runtime.context
    return _to_json(list(await customer_data.get_debts(ctx.customer_ref, ctx.debts)))


@tool
async def get_campaigns(debt_id: str, runtime: ToolRuntime[Any]) -> str:
    """List the active discount campaigns of one debt (discount, amount with discount, maximum
    number of installments, valid until). Only offer campaigns returned by this tool."""
    ctx: ClientContext = runtime.context
    try:
        found = await customer_data.get_campaigns(
            ctx.customer_ref, debt_id, ctx.debts, ctx.campaigns, ctx.today
        )
    except DebtNotFound as error:
        return _debt_not_found(error)
    return _to_json(list(found))


@tool
async def get_cna_status(runtime: ToolRuntime[Any]) -> str:
    """Status of the customer's no-debt certificate (constancia de no adeudo): its stages, how it
    is delivered and whether a payment is pending."""
    ctx: ClientContext = runtime.context
    return _to_json(await customer_data.get_cna_status(ctx.customer_ref, ctx.cna))


@tool
async def quote_agreement(
    debt_id: str, campaign_id: str, installments: int, runtime: ToolRuntime[Any]
) -> str:
    """Ask the company what the customer would pay for a debt with a campaign in a number of
    installments (1 = single payment). Returns the total, the monthly amount and the last
    installment. Never calculate these amounts yourself."""
    ctx: ClientContext = runtime.context
    try:
        quote = await agreements.quote_agreement(
            ctx.customer_ref, debt_id, campaign_id, installments, ctx.debts, ctx.agreements
        )
    except DebtNotFound as error:
        return _debt_not_found(error)
    except AgreementRejected as error:
        return _rejected(error)
    return _to_json(quote)


@tool
async def register_agreement(
    debt_id: str,
    campaign_id: str,
    installments: int,
    first_payment_date: date,
    runtime: ToolRuntime[Any],
) -> str:
    """Register the agreement once the customer chose the debt, the campaign, the installments
    and the first payment date (YYYY-MM-DD). The system asks the customer to confirm before it
    runs; do not ask for the confirmation yourself."""
    ctx: ClientContext = runtime.context
    request = AgreementRequest(
        debt_id=debt_id,
        campaign_id=campaign_id,
        installments=installments,
        first_payment_date=first_payment_date,
    )
    try:
        agreement = await agreements.register_agreement(
            ctx.customer_ref, request, ctx.debts, ctx.agreements
        )
    except DebtNotFound as error:
        return _debt_not_found(error)
    except AgreementRejected as error:
        return _rejected(error)
    # CompanyUnavailable is not caught: it reaches reply() and ends in the fallback text.
    return _to_json(agreement)


@tool(return_direct=True)
async def escalate_to_human(reason: str) -> str:
    """Hand the conversation to a person of the company. Use it when the customer asks for a
    person, disputes the debt, complains, insults, asks for a bigger discount than the campaigns
    offer, mentions a judicial debt, or talks about health or a death.

    reason: one short sentence in Spanish for the advisor, without personal data."""
    # Only the reason comes back: the router does the handoff and code writes what the customer
    # reads (the turn ends here, without another model call).
    return reason


COMPANY_TOOLS: tuple[BaseTool, ...] = (
    get_debts,
    get_campaigns,
    get_cna_status,
    quote_agreement,
    register_agreement,
)


def client_tools(available: frozenset[str]) -> list[BaseTool]:
    """The company tools whose API it configured (names = application.integrations.TOOLS), plus
    escalate_to_human, which is a Cléo rule and needs no API."""
    return [*(t for t in COMPANY_TOOLS if t.name in available), escalate_to_human]
