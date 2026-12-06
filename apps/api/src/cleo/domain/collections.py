"""Cléo's own collections model. Each company's data is translated into these types."""

from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class Currency(StrEnum):
    PEN = "PEN"
    USD = "USD"


class DebtStatus(StrEnum):
    OVERDUE = "OVERDUE"
    IN_AGREEMENT = "IN_AGREEMENT"
    PAID = "PAID"
    JUDICIAL = "JUDICIAL"


class Negotiation(StrEnum):
    ONLINE = "ONLINE"
    ADVISOR = "ADVISOR"
    NONE = "NONE"


class CampaignKind(StrEnum):
    LUMP_SUM = "LUMP_SUM"
    INSTALLMENTS = "INSTALLMENTS"


class CnaKind(StrEnum):
    ORIGINAL = "ORIGINAL"
    DUPLICATE = "DUPLICATE"


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")


class Debt(_Model):
    id: str
    origin_entity: str
    currency: Currency
    status: DebtStatus
    current_amount: Decimal
    total_amount: Decimal
    paid_amount: Decimal
    pending_amount: Decimal
    negotiation: Negotiation


class Campaign(_Model):
    id: str
    debt_id: str
    kind: CampaignKind
    description: str
    discount_percent: Decimal
    currency: Currency
    discounted_amount: Decimal
    max_installments: int
    valid_until: date

    def is_active(self, today: date) -> bool:
        return self.valid_until >= today


class AgreementRequest(_Model):
    debt_id: str
    campaign_id: str
    installments: int
    first_payment_date: date


class AgreementQuote(_Model):
    """What the customer would pay, calculated by the company, before negotiating."""

    debt_id: str
    campaign_id: str
    currency: Currency
    amount: Decimal
    installments: int
    monthly_amount: Decimal
    last_installment_amount: Decimal


class Agreement(_Model):
    """A registered negotiation (\"negociación\" for the customer)."""

    id: str
    debt_id: str
    currency: Currency
    amount: Decimal
    installments: int
    monthly_amount: Decimal
    last_installment_amount: Decimal
    first_payment_date: date


class CnaStage(_Model):
    name: str
    reached_at: date | None


class CnaPayment(_Model):
    currency: Currency
    amount: Decimal
    code: str


class CnaStatus(_Model):
    kind: CnaKind | None
    stages: tuple[CnaStage, ...] = ()
    delivery_channel: str | None = None
    payment: CnaPayment | None = None
