"""Companies (tenants): read from the database at runtime, from tenants/ only by the seed."""

from pathlib import Path
from uuid import UUID

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cleo.domain.tenant import BusinessHours, FaqEntry, PaymentMethod, Support, Tenant
from cleo.infrastructure import models


class TenantConfigError(Exception):
    """The configuration file cannot be used. The message names the field, never a secret."""


class _ConnectorFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_url_env: str
    api_key_env: str
    timeout_seconds: float = 5


class TenantFile(BaseModel):
    """tenants/<company>.yaml as written. Only the seed reads it."""

    model_config = ConfigDict(extra="forbid")

    id: str
    display_name: str
    description: str = ""
    assistant_name: str
    timezone: str
    chat_color: str = "#1D4ED8"
    support: Support
    payment_methods: tuple[PaymentMethod, ...]
    faq_file: Path
    connector: _ConnectorFile


def read_tenant_file(path: Path) -> tuple[TenantFile, Path]:
    """The validated YAML and the path of its FAQ file."""
    if not path.is_file():
        raise TenantConfigError(f"Tenant configuration not found: {path}")
    try:
        raw = TenantFile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except ValidationError as error:
        fields = ", ".join(".".join(str(part) for part in e["loc"]) for e in error.errors())
        raise TenantConfigError(f"Invalid tenant configuration {path.name}: {fields}") from None

    faq_file = path.parent / raw.faq_file
    if not faq_file.is_file() or not faq_file.read_text(encoding="utf-8").strip():
        raise TenantConfigError(f"FAQ file missing or empty: {faq_file}")
    return raw, faq_file


async def get_tenant_by_slug(session: AsyncSession, slug: str) -> Tenant | None:
    row = await session.scalar(
        select(models.Tenant).where(models.Tenant.slug == slug, models.Tenant.deleted_at.is_(None))
    )
    return await _to_domain(session, row)


async def get_tenant_by_id(session: AsyncSession, tenant_id: UUID) -> Tenant | None:
    row = await session.scalar(
        select(models.Tenant).where(
            models.Tenant.id == tenant_id, models.Tenant.deleted_at.is_(None)
        )
    )
    return await _to_domain(session, row)


async def get_faq(session: AsyncSession, tenant_id: UUID) -> list[FaqEntry]:
    rows = await session.scalars(
        select(models.FaqEntry)
        .where(models.FaqEntry.tenant_id == tenant_id, models.FaqEntry.deleted_at.is_(None))
        .order_by(models.FaqEntry.position)
    )
    return [FaqEntry(question=row.question, answer=row.answer) for row in rows]


async def _to_domain(session: AsyncSession, row: models.Tenant | None) -> Tenant | None:
    if row is None:
        return None
    methods = await session.scalars(
        select(models.PaymentMethod)
        .where(
            models.PaymentMethod.tenant_id == row.id,
            models.PaymentMethod.deleted_at.is_(None),
        )
        .order_by(models.PaymentMethod.position)
    )
    return Tenant(
        id=row.id,
        slug=row.slug,
        display_name=row.name,
        description=row.description,
        assistant_name=row.assistant_name,
        timezone=row.timezone,
        chat_color=row.chat_color,
        support=Support(
            business_hours=BusinessHours.model_validate({"days": row.business_hours}),
            phone=row.phone,
            whatsapp=row.whatsapp,
            email=row.email,
            judicial_contact=row.judicial_contact,
        ),
        payment_methods=tuple(PaymentMethod(name=m.name, how=m.instructions) for m in methods),
    )


def hours_to_json(hours: BusinessHours) -> list[dict[str, str]]:
    """What the business_hours column stores: [{"day": "MON", "opens": "09:00:00", …}, …]."""
    return [day.model_dump(mode="json") for day in hours.days]
