"""Cobranzas Demo: a fictitious collection company that exposes Cléo's standard contract.

It plays the role of a real company's backend: it owns the debts, decides the campaigns and
validates agreements. It knows nothing about Cléo's code; Cléo talks to it only over HTTP.
All data is fictitious and dates are relative to the day the API starts, so the demo works
on any day.
"""

import os
import re
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Annotated, Any

import jwt
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

CENT = Decimal("0.01")
MAX_DAYS_TO_FIRST_PAYMENT = 30
TENANT_SLUG = "cobranzas-demo"
IDENTITY_TOKEN_TTL = timedelta(minutes=15)
DEV_IDENTITY_SECRET = "dev-identity-secret-change-me-0123456789abc"  # gitleaks:allow (dev only)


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


class Debt(BaseModel):
    id: str
    origin_entity: str
    currency: Currency
    status: DebtStatus
    current_amount: Decimal
    total_amount: Decimal
    paid_amount: Decimal
    pending_amount: Decimal
    negotiation: Negotiation


class Campaign(BaseModel):
    id: str
    debt_id: str
    kind: CampaignKind
    description: str
    discount_percent: Decimal
    currency: Currency
    discounted_amount: Decimal
    max_installments: int
    valid_until: date


class QuoteRequest(BaseModel):
    debt_id: str
    campaign_id: str
    installments: int


class AgreementQuote(BaseModel):
    debt_id: str
    campaign_id: str
    currency: Currency
    amount: Decimal
    installments: int
    monthly_amount: Decimal
    last_installment_amount: Decimal


class AgreementRequest(BaseModel):
    debt_id: str
    campaign_id: str
    installments: int
    first_payment_date: date


class Agreement(BaseModel):
    id: str
    debt_id: str
    currency: Currency
    amount: Decimal
    installments: int
    monthly_amount: Decimal
    last_installment_amount: Decimal
    first_payment_date: date


class CnaStage(BaseModel):
    name: str
    reached_at: date | None


class CnaPayment(BaseModel):
    currency: Currency
    amount: Decimal
    code: str


class CnaStatus(BaseModel):
    kind: str | None
    stages: list[CnaStage] = []
    delivery_channel: str | None = None
    payment: CnaPayment | None = None


class TokenRequest(BaseModel):
    customer_ref: str


class IdentityToken(BaseModel):
    token: str


# Fixed, opaque customer references so the demo always uses the same customers.
WITH_CAMPAIGN = "3f2a6c1e-0001-4a8b-9c10-000000000001"
TWO_DEBTS = "3f2a6c1e-0002-4a8b-9c10-000000000002"
JUDICIAL = "3f2a6c1e-0003-4a8b-9c10-000000000003"
PAID_WITH_CNA = "3f2a6c1e-0004-4a8b-9c10-000000000004"
NEEDS_ADVISOR = "3f2a6c1e-0005-4a8b-9c10-000000000005"
EXPIRED_CAMPAIGN = "3f2a6c1e-0006-4a8b-9c10-000000000006"


def _debt(
    debt_id: str,
    current: str,
    *,
    currency: Currency = Currency.PEN,
    status_: DebtStatus = DebtStatus.OVERDUE,
    negotiation: Negotiation = Negotiation.ONLINE,
    total: str | None = None,
    paid: str = "0.00",
    origin: str = "Banco Andino Demo",
) -> Debt:
    total_amount = Decimal(total or current)
    return Debt(
        id=debt_id,
        origin_entity=origin,
        currency=currency,
        status=status_,
        current_amount=Decimal(current),
        total_amount=total_amount,
        paid_amount=Decimal(paid),
        pending_amount=total_amount - Decimal(paid),
        negotiation=negotiation,
    )


def _percent(description: str) -> str:
    match = re.search(r"(\d+) %", description)
    assert match, f"Demo campaign description without a percentage: {description}"
    return match.group(1)


def _campaign(
    campaign_id: str,
    debt_id: str,
    kind: CampaignKind,
    description: str,
    amount: str,
    max_installments: int,
    valid_until: date,
    currency: Currency = Currency.PEN,
) -> Campaign:
    return Campaign(
        id=campaign_id,
        debt_id=debt_id,
        kind=kind,
        description=description,
        discount_percent=Decimal(_percent(description)),
        currency=currency,
        discounted_amount=Decimal(amount),
        max_installments=max_installments,
        valid_until=valid_until,
    )


@dataclass
class CompanyState:
    today: date
    debts: dict[str, list[Debt]] = field(default_factory=dict)
    campaigns: dict[str, list[Campaign]] = field(default_factory=dict)
    cna: dict[str, CnaStatus] = field(default_factory=dict)
    agreements: dict[str, Agreement] = field(default_factory=dict)


def build_state(today: date) -> CompanyState:
    in_month = today + timedelta(days=28)
    in_two_weeks = today + timedelta(days=14)
    yesterday = today - timedelta(days=1)
    state = CompanyState(today=today)
    state.debts = {
        WITH_CAMPAIGN: [_debt("OP-100234", "4850.75")],
        TWO_DEBTS: [
            _debt(
                "OP-200118",
                "3120.40",
                status_=DebtStatus.IN_AGREEMENT,
                negotiation=Negotiation.NONE,
                total="1248.16",
                paid="312.04",
                origin="Caja Sol Demo",
            ),
            _debt("OP-200561", "1980.00", currency=Currency.USD, origin="Banco Andino Demo"),
        ],
        JUDICIAL: [
            _debt(
                "OP-300077", "15420.90", status_=DebtStatus.JUDICIAL, negotiation=Negotiation.NONE
            )
        ],
        PAID_WITH_CNA: [
            _debt(
                "OP-400310",
                "0.00",
                status_=DebtStatus.PAID,
                negotiation=Negotiation.NONE,
                total="2650.00",
                paid="2650.00",
            )
        ],
        NEEDS_ADVISOR: [_debt("OP-500642", "7310.25", negotiation=Negotiation.ADVISOR)],
        EXPIRED_CAMPAIGN: [_debt("OP-600905", "2240.60")],
    }
    state.campaigns = {
        "OP-100234": [
            _campaign(
                "CMP-1001",
                "OP-100234",
                CampaignKind.LUMP_SUM,
                "Pago único con 75 % de descuento",
                "1212.69",
                1,
                in_month,
            ),
            _campaign(
                "CMP-1002",
                "OP-100234",
                CampaignKind.INSTALLMENTS,
                "70 % de descuento hasta en 6 cuotas",
                "1455.23",
                6,
                in_month,
            ),
        ],
        "OP-200561": [
            _campaign(
                "CMP-2001",
                "OP-200561",
                CampaignKind.INSTALLMENTS,
                "60 % de descuento hasta en 4 cuotas",
                "792.00",
                4,
                in_two_weeks,
                currency=Currency.USD,
            ),
        ],
        "OP-500642": [
            _campaign(
                "CMP-5001",
                "OP-500642",
                CampaignKind.INSTALLMENTS,
                "65 % de descuento hasta en 8 cuotas",
                "2558.59",
                8,
                in_month,
            ),
        ],
        "OP-600905": [
            _campaign(
                "CMP-6001",
                "OP-600905",
                CampaignKind.LUMP_SUM,
                "Pago único con 80 % de descuento",
                "448.12",
                1,
                yesterday,
            ),
        ],
    }
    state.cna = {
        PAID_WITH_CNA: CnaStatus(
            kind="DUPLICATE",
            stages=[
                CnaStage(name="Pago pendiente", reached_at=today - timedelta(days=2)),
                CnaStage(name="Validar pago", reached_at=None),
                CnaStage(name="Pago aprobado", reached_at=None),
                CnaStage(name="Pendiente de envío", reached_at=None),
                CnaStage(name="Constancia enviada", reached_at=None),
            ],
            delivery_channel="EMAIL",
            payment=CnaPayment(currency=Currency.PEN, amount=Decimal("50.00"), code="CN400310"),
        ),
    }
    return state


def _reject(http_status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=http_status, detail={"code": code, "message": message})


def create_app(
    api_key: str,
    identity_secret: str,
    web_origin: str = "http://localhost:8090",
    today: date | None = None,
) -> FastAPI:
    app = FastAPI(title="Cobranzas Demo API", version="0.1.0")
    app.state.company = build_state(today or date.today())
    # Only the demo web calls this API from a browser (to get the identity token).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[web_origin],
        allow_methods=["POST"],
        allow_headers=["Content-Type"],
    )

    def require_api_key(x_api_key: Annotated[str | None, Header()] = None) -> None:
        if x_api_key != api_key:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")

    def company(request: Request) -> CompanyState:
        state: CompanyState = request.app.state.company
        return state

    State = Annotated[CompanyState, Depends(company)]

    def customer_debts(state: CompanyState, customer_ref: str) -> list[Debt]:
        if customer_ref not in state.debts:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")
        return state.debts[customer_ref]

    def customer_debt(state: CompanyState, customer_ref: str, debt_id: str) -> Debt:
        for debt in customer_debts(state, customer_ref):
            if debt.id == debt_id:
                return debt
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Debt not found")

    secured: Any = [Depends(require_api_key)]

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/cleo/token")
    def issue_identity_token(body: TokenRequest, state: State) -> IdentityToken:
        """Signs the short-lived identity token Cléo trusts (integraciones.md §3).

        A real company takes the customer from its own session; the demo web has a simulated
        login, so the customer_ref comes in the body. All demo customers are fictitious.
        """
        customer_debts(state, body.customer_ref)
        claims = {
            "tenant": TENANT_SLUG,
            "customer_ref": body.customer_ref,
            "exp": datetime.now(UTC) + IDENTITY_TOKEN_TTL,
        }
        return IdentityToken(token=jwt.encode(claims, identity_secret, algorithm="HS256"))

    @app.get("/customers/{customer_ref}/debts", dependencies=secured)
    def list_debts(customer_ref: str, state: State) -> list[Debt]:
        return customer_debts(state, customer_ref)

    @app.get("/customers/{customer_ref}/debts/{debt_id}/campaigns", dependencies=secured)
    def list_campaigns(customer_ref: str, debt_id: str, state: State) -> list[Campaign]:
        customer_debt(state, customer_ref, debt_id)
        return [c for c in state.campaigns.get(debt_id, []) if c.valid_until >= state.today]

    @app.get("/customers/{customer_ref}/cna", dependencies=secured)
    def get_cna(customer_ref: str, state: State) -> CnaStatus:
        customer_debts(state, customer_ref)
        return state.cna.get(customer_ref, CnaStatus(kind=None))

    @app.post("/customers/{customer_ref}/agreements/quote", dependencies=secured)
    def quote_agreement(customer_ref: str, body: QuoteRequest, state: State) -> AgreementQuote:
        debt = customer_debt(state, customer_ref, body.debt_id)
        _validate_debt(debt)
        campaign = _validate_campaign(state, body.debt_id, body.campaign_id)
        _validate_installments(body.installments, campaign)
        monthly, last = split_installments(campaign.discounted_amount, body.installments)
        return AgreementQuote(
            debt_id=debt.id,
            campaign_id=campaign.id,
            currency=campaign.currency,
            amount=campaign.discounted_amount,
            installments=body.installments,
            monthly_amount=monthly,
            last_installment_amount=last,
        )

    @app.post(
        "/customers/{customer_ref}/agreements",
        status_code=status.HTTP_201_CREATED,
        dependencies=secured,
    )
    def register_agreement(
        customer_ref: str,
        body: AgreementRequest,
        state: State,
        response: Response,
        idempotency_key: Annotated[str | None, Header()] = None,
    ) -> Agreement:
        if not idempotency_key:
            raise _reject(400, "missing_idempotency_key", "Falta el encabezado Idempotency-Key.")
        debt = customer_debt(state, customer_ref, body.debt_id)
        if idempotency_key in state.agreements:
            response.status_code = status.HTTP_200_OK
            return state.agreements[idempotency_key]

        _validate_debt(debt)
        campaign = _validate_campaign(state, body.debt_id, body.campaign_id)
        _validate_installments(body.installments, campaign)
        _validate_first_payment_date(state.today, body.first_payment_date)

        monthly, last = split_installments(campaign.discounted_amount, body.installments)
        agreement = Agreement(
            id=f"AC-{len(state.agreements) + 1:05d}",
            debt_id=debt.id,
            currency=campaign.currency,
            amount=campaign.discounted_amount,
            installments=body.installments,
            monthly_amount=monthly,
            last_installment_amount=last,
            first_payment_date=body.first_payment_date,
        )
        state.agreements[idempotency_key] = agreement
        _mark_in_agreement(state, customer_ref, debt, campaign.discounted_amount)
        return agreement

    return app


def _validate_debt(debt: Debt) -> None:
    if debt.status is DebtStatus.JUDICIAL:
        raise _reject(
            409,
            "debt_judicial",
            "Tu deuda está en proceso judicial y se atiende con nuestra área legal.",
        )
    if debt.status is DebtStatus.PAID:
        raise _reject(409, "debt_paid", "Esta deuda ya está pagada.")
    if debt.status is DebtStatus.IN_AGREEMENT:
        raise _reject(
            409,
            "agreement_exists",
            "Esta deuda ya tiene una negociación vigente; no se puede volver a negociar.",
        )
    if debt.negotiation is Negotiation.ADVISOR:
        raise _reject(
            409,
            "requires_advisor",
            "Esta deuda se negocia con un asesor. Te ayudamos a contactarlo.",
        )
    if debt.negotiation is Negotiation.NONE:
        raise _reject(409, "not_negotiable", "Esta deuda no se puede negociar en línea.")


def split_installments(amount: Decimal, installments: int) -> tuple[Decimal, Decimal]:
    """Monthly installment rounded to the cent; the last one absorbs the difference."""
    monthly = (amount / installments).quantize(CENT, ROUND_HALF_UP)
    return monthly, amount - monthly * (installments - 1)


def _validate_campaign(state: CompanyState, debt_id: str, campaign_id: str) -> Campaign:
    for campaign in state.campaigns.get(debt_id, []):
        if campaign.id == campaign_id:
            if campaign.valid_until < state.today:
                raise _reject(
                    409,
                    "campaign_expired",
                    "Esta campaña ya venció. Revisa las campañas vigentes de tu deuda.",
                )
            return campaign
    raise _reject(422, "campaign_not_found", "Esa campaña no corresponde a esta deuda.")


def _validate_installments(installments: int, campaign: Campaign) -> None:
    if not 1 <= installments <= campaign.max_installments:
        raise _reject(
            422,
            "invalid_installments",
            f"Esta campaña permite hasta {campaign.max_installments} cuota(s).",
        )


def _validate_first_payment_date(today: date, first_payment_date: date) -> None:
    last_day = today + timedelta(days=MAX_DAYS_TO_FIRST_PAYMENT)
    if not today <= first_payment_date <= last_day:
        raise _reject(
            422,
            "invalid_payment_date",
            f"La primera fecha de pago debe estar entre hoy y el {last_day:%d/%m/%Y}.",
        )


def _mark_in_agreement(
    state: CompanyState, customer_ref: str, debt: Debt, agreed_amount: Decimal
) -> None:
    updated = debt.model_copy(
        update={
            "status": DebtStatus.IN_AGREEMENT,
            "negotiation": Negotiation.NONE,
            "total_amount": agreed_amount,
            "pending_amount": agreed_amount - debt.paid_amount,
        }
    )
    state.debts[customer_ref] = [
        updated if d.id == debt.id else d for d in state.debts[customer_ref]
    ]


app = create_app(
    api_key=os.environ.get("DEMO_API_KEY", "demo-api-key-change-me"),
    identity_secret=os.environ.get("COBRANZAS_DEMO_IDENTITY_SECRET", DEV_IDENTITY_SECRET),
    web_origin=os.environ.get("DEMO_WEB_ORIGIN", "http://localhost:8090"),
)
