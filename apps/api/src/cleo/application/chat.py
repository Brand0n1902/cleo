"""Rules of a conversation that do not need the database: identity, handoff kind, fixed texts.

The database work lives in infrastructure/conversations.py; the routers combine both.
"""

import re
import unicodedata
from dataclasses import dataclass, replace
from datetime import date, datetime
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
    """What Cléo answers at the PÚBLICO level (no session) while the thread is in BOT mode.

    With a session the CLIENTE agent answers instead (api/routers/chat.py). The dispatcher and
    the PÚBLICO workflow (docs/plan_m2.md, step 4) replace this fixed text. `text` is already
    masked; `customer_ref` is None here until the dispatcher takes over.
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


def local_today(tenant: Tenant, now: datetime) -> date:
    """Today's date where the company works: at 20:00 in Lima the server (UTC) is already on
    tomorrow."""
    return now.astimezone(ZoneInfo(tenant.timezone)).date()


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


def _normalize(text: str) -> str:
    """Lowercase words without accents, punctuation or repeated letters: "¡Sííí!" -> "si"."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    no_accents = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    words_only = re.sub(r"[^\w\s]", " ", no_accents)
    return re.sub(r"(.)\1+", r"\1", words_only)


# Words that say yes, and harmless words that may go with them ("claro que sí").
_YES_WORDS = frozenset(
    _normalize(
        "si sip claro confirmo acepto acuerdo dale ok okey oki listo correcto perfecto "
        "vale ya supuesto bien"
    ).split()
)
_FILLER_WORDS = frozenset(_normalize("de por que quiero lo esta").split())


def is_confirmation(text: str) -> bool:
    """True only when the customer clearly says yes to the agreement summary.

    Spelling does not matter (case, accents, punctuation, repeated letters); words do: every
    word must be a yes or a filler, with at least one yes. A question never confirms. When in
    doubt it is False: Cléo asks again rather than register an agreement nobody wanted.
    """
    if "?" in text or "¿" in text:
        return False
    words = _normalize(text).split()
    allowed = _YES_WORDS | _FILLER_WORDS
    return any(w in _YES_WORDS for w in words) and all(w in allowed for w in words)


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
