"""One port per kind of company API. A company may offer only some of them."""

from typing import Protocol

from cleo.domain.collections import (
    Agreement,
    AgreementQuote,
    AgreementRequest,
    Campaign,
    CnaStatus,
    Debt,
)


class DebtSource(Protocol):
    async def list_debts(self, customer_ref: str) -> list[Debt]: ...


class CampaignSource(Protocol):
    async def list_campaigns(self, customer_ref: str, debt_id: str) -> list[Campaign]: ...


class AgreementGateway(Protocol):
    async def quote_agreement(
        self, customer_ref: str, debt_id: str, campaign_id: str, installments: int
    ) -> AgreementQuote: ...

    async def register_agreement(
        self, customer_ref: str, request: AgreementRequest, idempotency_key: str
    ) -> Agreement: ...


class CnaSource(Protocol):
    async def get_cna_status(self, customer_ref: str) -> CnaStatus: ...


class VaultRepository(Protocol):
    """Real values behind the privacy tags of a conversation ({'[DNI_1]': '45879632'})."""

    async def load(self, thread_id: str) -> dict[str, str]: ...

    async def save(self, thread_id: str, entries: dict[str, str]) -> None: ...
