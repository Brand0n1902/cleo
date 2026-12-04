"""Rules of a conversation that do not need the database: identity, handoff kind, fixed texts.

The database work lives in infrastructure/conversations.py; the routers combine both.
"""

from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

import jwt

from cleo import privacy
from cleo.application.ports import VaultRepository
from cleo.domain.tenant import Tenant

MAX_MESSAGE_LENGTH = 1000
DEFAULT_HANDOFF_REASON = "El cliente pidió hablar con una persona."
OUTCOMES = ("RESOLVED", "AGREEMENT_REGISTERED", "NO_RESPONSE", "OTHER_CHANNEL")
_WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")

HandoffKind = Literal["LIVE", "CALLBACK"]


@dataclass(frozen=True)
class ChatMessage:
    """A message of the transcript as the widget and the platform show it."""

    seq: int
    author: str
    text: str
    created_at: datetime
    advisor_name: str | None = None


async def bot_reply(tenant: Tenant, thread_id: UUID, customer_ref: str | None, text: str) -> str:
    """What Cléo answers to a customer message while the thread is in BOT mode.

    Connection point for the AI: the dispatcher, the PÚBLICO workflow and the CLIENTE agent
    (built with the user, docs/plan_m2.md) replace this fixed text. `text` is already masked;
    `customer_ref` comes only from a valid identity token (None = PÚBLICO level).
    """
    return (
        f"Hola, soy {tenant.assistant_name}, asistente virtual de {tenant.display_name}. "
        "Todavía estoy aprendiendo a responder tus consultas. Si quieres, toca «Hablar con una "
        "persona» y te comunico con alguien del equipo."
    )


def read_identity_token(token: str | None, tenant_slug: str, secret: str | None) -> str | None:
    """The customer_ref of a valid token signed by this company; None means no session.

    The token is {tenant, customer_ref, exp} signed with HS256 (docs/arquitectura/integraciones.md
    §3). Expired, altered, foreign or malformed tokens are never an error: just no session.
    """
    if not token or not secret:
        return None
    try:
        claims = jwt.decode(token, secret, algorithms=["HS256"], options={"require": ["exp"]})
    except jwt.PyJWTError:
        return None
    customer_ref = claims.get("customer_ref")
    if claims.get("tenant") != tenant_slug or not isinstance(customer_ref, str):
        return None
    return customer_ref.strip() or None


def is_business_time(tenant: Tenant, now: datetime) -> bool:
    hours = tenant.support.business_hours
    local = now.astimezone(ZoneInfo(tenant.timezone))
    return _WEEKDAYS[local.weekday()] in hours.days and hours.opens <= local.time() < hours.closes


def handoff_kind(tenant: Tenant, someone_available: bool, now: datetime) -> HandoffKind:
    """LIVE when a person can continue the chat now; otherwise a request to be contacted."""
    return "LIVE" if someone_available and is_business_time(tenant, now) else "CALLBACK"


def callback_channel(tenant: Tenant) -> str:
    support = tenant.support
    if support.whatsapp:
        return "WhatsApp"
    return "teléfono" if support.phone else "correo"


def start_of_day(tenant: Tenant, now: datetime) -> datetime:
    """Midnight of today in the company's time zone ("cerrados hoy")."""
    return now.astimezone(ZoneInfo(tenant.timezone)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )


def customer_label(customer_ref: str | None) -> str:
    """How the platform names the customer: a short reference, never a document."""
    if customer_ref is None:
        return "Visitante sin sesión"
    return f"Cliente ···{customer_ref[-6:]}"


def advisor_joined(advisor_first_name: str) -> str:
    return f"{advisor_first_name} se unió a la conversación."


def returned_to_bot(tenant: Tenant) -> str:
    return f"{tenant.assistant_name} retoma la conversación."


def conversation_closed() -> str:
    return "La conversación terminó. Si necesitas algo más, escríbenos por aquí."


async def mask_text(vault: VaultRepository, thread_id: UUID, text: str) -> str:
    """Hide personal data before storing; the real values go to the thread's vault."""
    known = await vault.load(str(thread_id))
    result = await privacy.mask_async(text, known)
    if result.new_entries:
        await vault.save(str(thread_id), result.new_entries)
    return result.text


async def rehydrate_messages(
    vault: VaultRepository, thread_id: UUID, messages: list[ChatMessage]
) -> list[ChatMessage]:
    """The messages with the real values back, for the customer or the company's advisors."""
    if not messages:
        return []
    entries = await vault.load(str(thread_id))
    return [replace(m, text=privacy.rehydrate(m.text, entries)) for m in messages]
