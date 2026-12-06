"""Small builders for test data in Cléo's model."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from cleo.domain.collections import (
    Campaign,
    CampaignKind,
    Currency,
    Debt,
    DebtStatus,
    Negotiation,
)
from cleo.domain.tenant import Tenant
from cleo.infrastructure.tenants import read_tenant_file


def debt(debt_id: str = "D-1", currency: Currency = Currency.PEN) -> Debt:
    return Debt(
        id=debt_id,
        origin_entity="Banco Andino Demo",
        currency=currency,
        status=DebtStatus.OVERDUE,
        current_amount=Decimal("4850.75"),
        total_amount=Decimal("4850.75"),
        paid_amount=Decimal("0.00"),
        pending_amount=Decimal("4850.75"),
        negotiation=Negotiation.ONLINE,
    )


def campaign(campaign_id: str, debt_id: str = "D-1", valid_until: date | None = None) -> Campaign:
    return Campaign(
        id=campaign_id,
        debt_id=debt_id,
        kind=CampaignKind.INSTALLMENTS,
        description="70 % de descuento",
        discount_percent=Decimal("70"),
        currency=Currency.PEN,
        discounted_amount=Decimal("1455.23"),
        max_installments=6,
        valid_until=valid_until or date.today() + timedelta(days=30),
    )


DEMO_TENANT_FILE = Path(__file__).parents[3] / "tenants" / "cobranzas-demo.yaml"


def demo_tenant() -> Tenant:
    """Cobranzas Demo as Cléo reads it from the database, built from its seed file."""
    raw, _ = read_tenant_file(DEMO_TENANT_FILE)
    return Tenant(
        id=uuid4(),
        slug=raw.id,
        display_name=raw.display_name,
        description=raw.description,
        assistant_name=raw.assistant_name,
        timezone=raw.timezone,
        chat_color=raw.chat_color,
        support=raw.support,
        payment_methods=raw.payment_methods,
    )


class FakeModel(GenericFakeChatModel):
    """Answers with the scripted messages; create_agent calls bind_tools, which it ignores."""

    def bind_tools(self, tools: Any, **kwargs: Any) -> "FakeModel":
        return self


def model(*messages: AIMessage) -> FakeModel:
    return FakeModel(messages=iter(messages))


def calls(name: str, args: dict[str, Any] | None = None) -> AIMessage:
    return AIMessage("", tool_calls=[{"name": name, "args": args or {}, "id": str(uuid4())}])
