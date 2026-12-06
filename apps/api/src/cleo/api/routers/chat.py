"""Public chat API used by the widget (contract in openspec/changes/platform-foundation/design.md).

No cookie: the identity comes only from the company's token, and the thread_id is the
conversation's secret. CORS applies only to these routes (ChatCorsMiddleware).
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver
from pydantic import BaseModel
from starlette.middleware.cors import CORSMiddleware
from starlette.types import Receive, Scope, Send

from cleo import guardrails
from cleo.agent import client_agent, public_workflow
from cleo.agent.tools import ClientContext
from cleo.agent.tracing import trace_block
from cleo.api.deps import DbSession
from cleo.application import chat, replies
from cleo.application.chat import ChatMessage
from cleo.application.errors import CompanyUnavailable
from cleo.application.ports import VaultRepository
from cleo.domain.tenant import Tenant
from cleo.infrastructure import conversations
from cleo.infrastructure.company import build_company_client
from cleo.infrastructure.conversations import ThreadState
from cleo.infrastructure.db import get_session_factory
from cleo.infrastructure.settings import get_settings, identity_secret
from cleo.infrastructure.tenants import get_faq, get_tenant_by_id, get_tenant_by_slug
from cleo.infrastructure.vault import PostgresVaultRepository

router = APIRouter()

THREAD_NOT_FOUND = "No encontramos esta conversación."
SENSITIVE_REASON = "Tema sensible: salud o fallecimiento."


class ChatCorsMiddleware(CORSMiddleware):
    """CORS for the public chat only; the platform stays same-origin."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"].startswith("/api/chat/"):
            await super().__call__(scope, receive, send)
        else:
            await self.app(scope, receive, send)


def get_vault() -> VaultRepository:
    return PostgresVaultRepository(get_session_factory(), get_settings().vault_key)


Vault = Annotated[VaultRepository, Depends(get_vault)]


@dataclass(frozen=True)
class AgentDeps:
    checkpointer: BaseCheckpointSaver[Any]
    model: BaseChatModel | None = None  # None = OpenAI; tests inject a fake model
    public_model: BaseChatModel | None = None  # the PÚBLICO classifier, same rule


def get_agent_deps(request: Request) -> AgentDeps:
    """The checkpointer the lifespan opened (api/app.py)."""
    return AgentDeps(request.app.state.checkpointer)


Agent = Annotated[AgentDeps, Depends(get_agent_deps)]


class Appearance(BaseModel):
    company_name: str
    assistant_name: str
    chat_color: str
    # The company's channels, for the widget's fallback message ("" when not configured).
    phone: str
    whatsapp: str
    email: str


class OpenThread(BaseModel):
    identity_token: str | None = None


class ThreadOpened(BaseModel):
    thread_id: UUID


class CustomerMessage(BaseModel):
    text: str
    identity_token: str | None = None


class MessageOut(BaseModel):
    seq: int
    author: str
    text: str
    created_at: datetime
    advisor_name: str | None = None


class NewMessages(BaseModel):
    messages: list[MessageOut]


class Transcript(BaseModel):
    mode: str
    messages: list[MessageOut]


class HandoffRequest(BaseModel):
    reason: str | None = None


class HandoffResult(BaseModel):
    kind: str
    message: str


def to_out(messages: list[ChatMessage]) -> list[MessageOut]:
    return [
        MessageOut(
            seq=m.seq,
            author=m.author,
            text=m.text,
            created_at=m.created_at,
            advisor_name=m.advisor_name if m.author == "ADVISOR" else None,
        )
        for m in messages
    ]


def clean_text(text: str) -> str:
    """The message to store, or 400 if it cannot be stored."""
    text = text.strip()
    if not text:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Escribe un mensaje.")
    if len(text) > chat.MAX_MESSAGE_LENGTH:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, replies.message_too_long())
    return text


async def _tenant_by_slug(session: DbSession, slug: str) -> Tenant:
    tenant = await get_tenant_by_slug(session, slug)
    if tenant is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No encontramos esa empresa.")
    return tenant


async def _locked_thread(session: DbSession, thread_id: UUID) -> tuple[ThreadState, Tenant]:
    thread = await conversations.lock_thread(session, thread_id)
    tenant = await get_tenant_by_id(session, thread.tenant_id) if thread else None
    if thread is None or tenant is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, THREAD_NOT_FOUND)
    return thread, tenant


def _identity(token: str | None, tenant: Tenant) -> str | None:
    return chat.read_identity_token(token, tenant.slug, identity_secret(tenant.slug))


@router.get("/{slug}/appearance")
async def appearance(slug: str, session: DbSession) -> Appearance:
    tenant = await _tenant_by_slug(session, slug)
    return Appearance(
        company_name=tenant.display_name,
        assistant_name=tenant.assistant_name,
        chat_color=tenant.chat_color,
        phone=tenant.support.phone,
        whatsapp=tenant.support.whatsapp,
        email=tenant.support.email,
    )


@router.post("/{slug}/threads")
async def open_thread(
    slug: str, session: DbSession, body: OpenThread | None = None
) -> ThreadOpened:
    tenant = await _tenant_by_slug(session, slug)
    customer_ref = _identity(body.identity_token if body else None, tenant)
    thread_id = await conversations.create_thread(session, tenant.id, customer_ref)
    await session.commit()
    return ThreadOpened(thread_id=thread_id)


@router.post("/threads/{thread_id}/messages")
async def send_message(
    thread_id: UUID, body: CustomerMessage, session: DbSession, vault: Vault, agent: Agent
) -> NewMessages:
    text = clean_text(body.text)
    thread, tenant = await _locked_thread(session, thread_id)
    if thread.mode == "CLOSED":
        # The widget starts a new thread when it sees this.
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta conversación terminó.")

    customer_ref = _identity(body.identity_token, tenant)
    if customer_ref and thread.customer_ref and customer_ref != thread.customer_ref:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Esta conversación es de otra sesión. Abre una nueva."
        )
    if customer_ref and thread.customer_ref is None:
        await conversations.set_customer_ref(session, thread_id, customer_ref)

    masked = await chat.mask_text(vault, thread_id, text)
    created = [await conversations.append_message(session, thread_id, "CUSTOMER", masked)]
    if thread.mode == "BOT":
        # Code decides before any LLM: clean_text already rejected empty and too long messages.
        decision = guardrails.check_input(masked)
        if decision.reason is not None:
            trace_block(tenant, "input_guardrail", masked, [decision.reason])
        if decision.action == guardrails.InputAction.REJECT:
            reply = replies.manipulation()
            created.append(await conversations.append_message(session, thread_id, "BOT", reply))
        elif decision.action == guardrails.InputAction.ESCALATE:
            intro = replies.sensitive(tenant)
            created += await _escalate(session, vault, tenant, thread_id, intro, SENSITIVE_REASON)
        else:
            answer = await _bot_answer(session, tenant, thread_id, customer_ref, masked, agent)
            if isinstance(answer, client_agent.Escalation):
                intro = replies.escalation_intro(tenant)
                created += await _escalate(session, vault, tenant, thread_id, intro, answer.reason)
            else:
                created.append(
                    await conversations.append_message(session, thread_id, "BOT", answer)
                )
    await session.commit()
    return NewMessages(messages=to_out(await chat.rehydrate_messages(vault, thread_id, created)))


async def _escalate(
    session: DbSession,
    vault: VaultRepository,
    tenant: Tenant,
    thread_id: UUID,
    intro: str,
    reason: str,
) -> list[ChatMessage]:
    """Fixed texts, never the model's: a phrase from Cléo, then the handoff notice."""
    bot_message = await conversations.append_message(session, thread_id, "BOT", intro)
    outcome = await _handoff(session, vault, tenant, thread_id, reason)
    notice = outcome.system_message or await conversations.append_message(
        session, thread_id, "SYSTEM", outcome.message
    )
    return [bot_message, notice]


async def _bot_answer(
    session: DbSession,
    tenant: Tenant,
    thread_id: UUID,
    customer_ref: str | None,
    text: str,
    agent: AgentDeps,
) -> str | client_agent.Escalation:
    """The dispatcher, in code: with a session the CLIENTE agent answers; without one, the
    PÚBLICO workflow, which gets the company's FAQ from here (agent/ never reads the database)."""
    if customer_ref is None:
        faq = await get_faq(session, tenant.id)
        return await public_workflow.reply(tenant, text, faq, agent.public_model)
    company = await build_company_client(session, tenant)
    today = chat.local_today(tenant, datetime.now(UTC))
    context = ClientContext(customer_ref, company, company, company, company, today)
    try:
        return await client_agent.reply(
            tenant,
            thread_id,
            text,
            context,
            company.available_tools,
            agent.checkpointer,
            agent.model,
        )
    except CompanyUnavailable:
        # A fixed text, never the model: it could fill the gap with an invented amount.
        return replies.fallback(tenant)


@router.get("/threads/{thread_id}/messages")
async def read_messages(
    thread_id: UUID, session: DbSession, vault: Vault, after_seq: int = 0
) -> Transcript:
    thread = await conversations.get_thread(session, thread_id)
    if thread is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, THREAD_NOT_FOUND)
    messages = await conversations.list_messages(session, thread_id, after_seq)
    return Transcript(
        mode=thread.mode,
        messages=to_out(await chat.rehydrate_messages(vault, thread_id, messages)),
    )


@router.post("/threads/{thread_id}/handoff")
async def request_person(
    thread_id: UUID, session: DbSession, vault: Vault, body: HandoffRequest | None = None
) -> HandoffResult:
    _, tenant = await _locked_thread(session, thread_id)
    outcome = await _handoff(session, vault, tenant, thread_id, body.reason if body else None)
    await session.commit()
    return HandoffResult(kind=outcome.kind, message=outcome.message)


@dataclass(frozen=True)
class HandoffOutcome:
    kind: str
    message: str
    system_message: ChatMessage | None  # None when the thread already had an open handoff


async def _handoff(
    session: DbSession, vault: VaultRepository, tenant: Tenant, thread_id: UUID, reason: str | None
) -> HandoffOutcome:
    """Hand the thread to a person: the «Hablar con una persona» button and the agent's tool.

    The caller holds the thread lock and commits.
    """
    existing = await conversations.open_handoff_of(session, thread_id)
    if existing is not None:
        return HandoffOutcome(existing.kind, _handoff_message(tenant, existing.kind), None)

    available = await conversations.someone_available(session, tenant.id)
    kind = chat.handoff_kind(tenant, available, datetime.now(UTC))
    reason = (reason or "").strip()[:500]
    reason = (
        await chat.mask_text(vault, thread_id, reason) if reason else chat.DEFAULT_HANDOFF_REASON
    )
    message = _handoff_message(tenant, kind)

    await conversations.create_handoff(session, tenant.id, thread_id, kind, reason)
    await conversations.set_mode(session, thread_id, "ADVISOR")
    system_message = await conversations.append_message(session, thread_id, "SYSTEM", message)
    return HandoffOutcome(kind, message, system_message)


def _handoff_message(tenant: Tenant, kind: str) -> str:
    if kind == "LIVE":
        return replies.live_handoff()
    return replies.callback(tenant, chat.callback_channel(tenant))
