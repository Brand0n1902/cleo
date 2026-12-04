"""A company (tenant) and what Cléo says on its behalf. Secrets are never part of it."""

from datetime import time
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class _Config(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class BusinessHours(_Config):
    days: tuple[str, ...]
    opens: time
    closes: time


class Support(_Config):
    business_hours: BusinessHours
    phone: str
    whatsapp: str
    email: str
    judicial_contact: str


class PaymentMethod(_Config):
    name: str
    how: str


class FaqEntry(_Config):
    question: str
    answer: str


class Tenant(_Config):
    id: UUID
    slug: str
    display_name: str
    description: str
    assistant_name: str
    timezone: str
    chat_color: str
    support: Support
    payment_methods: tuple[PaymentMethod, ...]
