"""HTTP connector to a company API that speaks Cléo's standard contract.

Each operation calls the endpoint the company configured for its tool (tenant_apis).
"""

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

import httpx
from pydantic import TypeAdapter, ValidationError

from cleo.application.errors import AgreementRejected, CompanyUnavailable, DebtNotFound
from cleo.application.integrations import DEFAULT_KEY_HEADER, DEFAULT_TIMEOUT, TOOLS
from cleo.domain.collections import (
    Agreement,
    AgreementQuote,
    AgreementRequest,
    Campaign,
    CnaStatus,
    Debt,
)

logger = logging.getLogger(__name__)

_DEBTS = TypeAdapter(list[Debt])
_CAMPAIGNS = TypeAdapter(list[Campaign])


@dataclass(frozen=True)
class Endpoint:
    """Where and how to call one tool's API. `url` keeps placeholders like {customer_ref}."""

    method: str
    url: str
    headers: dict[str, str] = field(default_factory=dict)
    timeout_seconds: float = DEFAULT_TIMEOUT

    def render(self, values: Mapping[str, str]) -> str:
        url = self.url
        for name, value in values.items():
            # Encoded, so a value can never change the path or the host.
            url = url.replace("{" + name + "}", quote(value, safe=""))
        return url


class CompanyApiClient:
    def __init__(
        self,
        endpoints: Mapping[str, Endpoint],
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._endpoints = dict(endpoints)
        self._transport = transport  # Tests inject httpx.MockTransport here.

    @classmethod
    def standard(
        cls,
        base_url: str,
        api_key: str,
        timeout_seconds: float = DEFAULT_TIMEOUT,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> "CompanyApiClient":
        """All five tools on Cléo's standard routes under `base_url`, with an API key."""
        headers = {DEFAULT_KEY_HEADER: api_key}
        return cls(
            {
                tool: Endpoint(
                    spec.methods[0], base_url + spec.standard_path, headers, timeout_seconds
                )
                for tool, spec in TOOLS.items()
            },
            transport,
        )

    @property
    def available_tools(self) -> frozenset[str]:
        """The tools this company configured and enabled."""
        return frozenset(self._endpoints)

    async def list_debts(self, customer_ref: str) -> list[Debt]:
        response = await self._request("get_debts", {"customer_ref": customer_ref})
        self._raise_for_status(response)
        return self._parse(_DEBTS, response)

    async def list_campaigns(self, customer_ref: str, debt_id: str) -> list[Campaign]:
        response = await self._request(
            "get_campaigns", {"customer_ref": customer_ref, "debt_id": debt_id}
        )
        if response.status_code == 404:
            raise DebtNotFound(debt_id)
        self._raise_for_status(response)
        return self._parse(_CAMPAIGNS, response)

    async def get_cna_status(self, customer_ref: str) -> CnaStatus:
        response = await self._request("get_cna_status", {"customer_ref": customer_ref})
        self._raise_for_status(response)
        return self._parse(TypeAdapter(CnaStatus), response)

    async def quote_agreement(
        self, customer_ref: str, debt_id: str, campaign_id: str, installments: int
    ) -> AgreementQuote:
        response = await self._request(
            "quote_agreement",
            {"customer_ref": customer_ref},
            json={"debt_id": debt_id, "campaign_id": campaign_id, "installments": installments},
        )
        self._raise_for_rejection(response, debt_id)
        self._raise_for_status(response)
        return self._parse(TypeAdapter(AgreementQuote), response)

    async def register_agreement(
        self, customer_ref: str, request: AgreementRequest, idempotency_key: str
    ) -> Agreement:
        # Writes are never retried: the idempotency key protects a retry made by the caller.
        response = await self._request(
            "register_agreement",
            {"customer_ref": customer_ref},
            json=request.model_dump(mode="json"),
            headers={"Idempotency-Key": idempotency_key},
        )
        self._raise_for_rejection(response, request.debt_id)
        self._raise_for_status(response)
        return self._parse(TypeAdapter(Agreement), response)

    async def _request(
        self,
        tool: str,
        values: Mapping[str, str],
        json: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        endpoint = self._endpoints.get(tool)
        if endpoint is None:
            logger.warning("Company API for %s is not configured or is disabled", tool)
            raise CompanyUnavailable
        try:
            async with httpx.AsyncClient(
                headers=endpoint.headers,
                timeout=endpoint.timeout_seconds,
                transport=self._transport,
            ) as client:
                return await client.request(
                    endpoint.method, endpoint.render(values), json=json, headers=headers
                )
        except httpx.HTTPError as error:
            logger.warning("Company API %s failed: %s", tool, error)
            raise CompanyUnavailable from error

    @staticmethod
    def _raise_for_rejection(response: httpx.Response, debt_id: str) -> None:
        if response.status_code == 404:
            raise DebtNotFound(debt_id)
        if response.status_code in (409, 422):
            code, message = _business_error(response)
            raise AgreementRejected(code, message)

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        if response.is_success:
            return
        logger.warning(
            "Company API answered %s for %s", response.status_code, response.request.url.path
        )
        raise CompanyUnavailable

    @staticmethod
    def _parse[T](adapter: TypeAdapter[T], response: httpx.Response) -> T:
        try:
            return adapter.validate_json(response.content)
        except ValidationError as error:
            # Never return partial or guessed data: an invalid answer is an unavailable company.
            logger.warning("Company API sent data that does not match Cléo's model: %s", error)
            raise CompanyUnavailable from error


def _business_error(response: httpx.Response) -> tuple[str, str]:
    try:
        detail = response.json()["detail"]
        return str(detail["code"]), str(detail["message"])
    except (ValueError, KeyError, TypeError):
        return "rejected", "La empresa no aceptó el acuerdo."
