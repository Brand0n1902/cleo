"""Advisor inbox: the cases Cléo handed to a person, attended in the same thread.

Every endpoint works on the user's company (TenantScope). Texts come back rehydrated: the
company's advisors may see what their customer wrote.
"""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from cleo import privacy
from cleo.api.deps import DbSession, TenantScope, require_roles
from cleo.api.routers.chat import MessageOut, NewMessages, Vault, clean_text, to_out
from cleo.application import chat
from cleo.application.accounts import CurrentUser
from cleo.application.customer_data import get_campaigns, get_cna_status, get_debts
from cleo.application.errors import CompanyUnavailable, DebtNotFound
from cleo.domain.collections import Campaign, CnaStatus, Debt
from cleo.domain.tenant import Tenant
from cleo.infrastructure import conversations
from cleo.infrastructure.company import build_company_client
from cleo.infrastructure.conversations import HandoffView, Tab
from cleo.infrastructure.tenants import get_tenant_by_id

router = APIRouter()

InboxUser = Annotated[CurrentUser, Depends(require_roles("ADMIN", "SUPERVISOR", "ADVISOR"))]

CASE_NOT_FOUND = "No encontramos este caso."
NOT_YOURS = "Este caso no está a tu cargo."
COMPANY_DOWN = "No pudimos consultar los datos del cliente. Inténtalo en unos minutos."


class HandoffItem(BaseModel):
    id: UUID
    thread_id: UUID
    kind: str
    status: str
    reason: str
    customer_label: str
    has_session: bool
    preview: str
    created_at: datetime
    taken_at: datetime | None
    ended_at: datetime | None
    outcome: str | None
    advisor_id: UUID | None
    advisor_name: str | None


class Counts(BaseModel):
    waiting: int
    callbacks: int
    mine: int
    closed_today: int


class InboxPage(BaseModel):
    counts: Counts
    is_available: bool
    items: list[HandoffItem]


class CaseDetail(BaseModel):
    handoff: HandoffItem
    summary: str
    mode: str
    messages: list[MessageOut]


class DebtWithCampaigns(Debt):
    campaigns: list[Campaign]


class CustomerCard(BaseModel):
    has_session: bool
    customer_label: str
    available: bool
    notice: str | None = None
    debts: list[DebtWithCampaigns] = []
    cna: CnaStatus | None = None


class AdvisorReply(BaseModel):
    text: str


class CloseRequest(BaseModel):
    outcome: str


class Availability(BaseModel):
    is_available: bool


async def _items(
    vault: Vault, views: list[HandoffView], previews: dict[UUID, str]
) -> list[HandoffItem]:
    items = []
    for view in views:
        preview = previews.get(view.thread_id, "")
        if preview:
            entries = await vault.load(str(view.thread_id))
            preview = privacy.rehydrate(preview, entries)
        items.append(
            HandoffItem(
                id=view.id,
                thread_id=view.thread_id,
                kind=view.kind,
                status=view.status,
                reason=view.reason,
                customer_label=chat.customer_label(view.customer_ref),
                has_session=view.customer_ref is not None,
                preview=preview,
                created_at=view.created_at,
                taken_at=view.taken_at,
                ended_at=view.ended_at,
                outcome=view.outcome,
                advisor_id=view.advisor_id,
                advisor_name=view.advisor_name,
            )
        )
    return items


async def _item(session: DbSession, vault: Vault, view: HandoffView) -> HandoffItem:
    previews = await conversations.last_customer_texts(session, [view.thread_id])
    return (await _items(vault, [view], previews))[0]


async def _tenant(session: DbSession, tenant_id: UUID) -> Tenant:
    tenant = await get_tenant_by_id(session, tenant_id)
    if tenant is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La empresa no existe.")
    return tenant


async def _case(session: DbSession, tenant_id: UUID, handoff_id: UUID) -> HandoffView:
    view = await conversations.get_handoff(session, tenant_id, handoff_id)
    if view is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, CASE_NOT_FOUND)
    return view


async def _my_case(
    session: DbSession, tenant_id: UUID, handoff_id: UUID, user: CurrentUser, lock: bool = False
) -> HandoffView:
    """The case if this user took it and is attending it; with `lock`, inside the thread's turn."""
    view = await _case(session, tenant_id, handoff_id)
    if lock:
        await conversations.lock_thread(session, view.thread_id)
        view = await _case(session, tenant_id, handoff_id)
    if view.status != "TAKEN" or view.advisor_id != user.id:
        raise HTTPException(status.HTTP_409_CONFLICT, NOT_YOURS)
    return view


@router.get("/handoffs")
async def list_cases(
    user: InboxUser, tenant_id: TenantScope, session: DbSession, vault: Vault, tab: Tab = "waiting"
) -> InboxPage:
    tenant = await _tenant(session, tenant_id)
    day_start = chat.start_of_day(tenant, datetime.now(UTC))
    views = await conversations.list_handoffs(session, tenant_id, tab, user.id, day_start)
    previews = await conversations.last_customer_texts(session, [v.thread_id for v in views])
    return InboxPage(
        counts=Counts(**await conversations.count_handoffs(session, tenant_id, user.id, day_start)),
        is_available=await conversations.is_available(session, user.id),
        items=await _items(vault, views, previews),
    )


@router.get("/handoffs/{handoff_id}")
async def case_detail(
    handoff_id: UUID,
    _: InboxUser,
    tenant_id: TenantScope,
    session: DbSession,
    vault: Vault,
    after_seq: int = 0,
) -> CaseDetail:
    view = await _case(session, tenant_id, handoff_id)
    thread = await conversations.get_thread(session, view.thread_id)
    if thread is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, CASE_NOT_FOUND)
    messages = await conversations.list_messages(session, view.thread_id, after_seq)
    return CaseDetail(
        handoff=await _item(session, vault, view),
        # Empty until the AI writes the summary at handoff time (built with the user).
        summary=view.summary,
        mode=thread.mode,
        messages=to_out(await chat.rehydrate_messages(vault, view.thread_id, messages)),
    )


@router.get("/handoffs/{handoff_id}/customer")
async def customer_card(
    handoff_id: UUID, _: InboxUser, tenant_id: TenantScope, session: DbSession
) -> CustomerCard:
    view = await _case(session, tenant_id, handoff_id)
    label = chat.customer_label(view.customer_ref)
    if view.customer_ref is None:
        return CustomerCard(has_session=False, customer_label=label, available=True)

    tenant = await _tenant(session, tenant_id)
    ref = view.customer_ref
    try:
        company = await build_company_client(session, tenant)
        debts = []
        for debt in await get_debts(ref, company):
            try:
                campaigns = await get_campaigns(ref, debt.id, company, company)
            except DebtNotFound:
                campaigns = []
            debts.append(DebtWithCampaigns(**debt.model_dump(), campaigns=campaigns))
        cna = await get_cna_status(ref, company)
    except CompanyUnavailable:
        return CustomerCard(
            has_session=True, customer_label=label, available=False, notice=COMPANY_DOWN
        )
    return CustomerCard(
        has_session=True, customer_label=label, available=True, debts=debts, cna=cna
    )


@router.post("/handoffs/{handoff_id}/take")
async def take_case(
    handoff_id: UUID, user: InboxUser, tenant_id: TenantScope, session: DbSession, vault: Vault
) -> HandoffItem:
    if not await conversations.take_handoff(session, tenant_id, handoff_id, user.id):
        await _case(session, tenant_id, handoff_id)  # 404 if it does not exist
        raise HTTPException(status.HTTP_409_CONFLICT, "Otro asesor ya tomó este caso.")
    view = await _case(session, tenant_id, handoff_id)
    first_name = user.full_name.split(" ")[0]
    await conversations.append_message(
        session, view.thread_id, "SYSTEM", chat.advisor_joined(first_name)
    )
    await session.commit()
    return await _item(session, vault, view)


@router.post("/handoffs/{handoff_id}/messages")
async def reply(
    handoff_id: UUID,
    body: AdvisorReply,
    user: InboxUser,
    tenant_id: TenantScope,
    session: DbSession,
    vault: Vault,
) -> NewMessages:
    text = clean_text(body.text)
    view = await _my_case(session, tenant_id, handoff_id, user)
    masked = await chat.mask_text(vault, view.thread_id, text)
    message = await conversations.append_message(
        session,
        view.thread_id,
        "ADVISOR",
        masked,
        advisor_id=user.id,
        advisor_name=user.full_name.split(" ")[0],
    )
    await session.commit()
    rehydrated = await chat.rehydrate_messages(vault, view.thread_id, [message])
    return NewMessages(messages=to_out(rehydrated))


@router.post("/handoffs/{handoff_id}/return")
async def return_to_bot(
    handoff_id: UUID, user: InboxUser, tenant_id: TenantScope, session: DbSession, vault: Vault
) -> HandoffItem:
    view = await _my_case(session, tenant_id, handoff_id, user, lock=True)
    tenant = await _tenant(session, tenant_id)
    await conversations.end_handoff(session, handoff_id, "RETURNED")
    await conversations.set_mode(session, view.thread_id, "BOT")
    await conversations.append_message(
        session, view.thread_id, "SYSTEM", chat.returned_to_bot(tenant)
    )
    await session.commit()
    return await _item(session, vault, await _case(session, tenant_id, handoff_id))


@router.post("/handoffs/{handoff_id}/close")
async def close_case(
    handoff_id: UUID,
    body: CloseRequest,
    user: InboxUser,
    tenant_id: TenantScope,
    session: DbSession,
    vault: Vault,
) -> HandoffItem:
    if body.outcome not in chat.OUTCOMES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Elige un resultado válido.")
    view = await _my_case(session, tenant_id, handoff_id, user, lock=True)
    await conversations.end_handoff(session, handoff_id, "CLOSED", body.outcome)
    await conversations.set_mode(session, view.thread_id, "CLOSED")
    await conversations.append_message(
        session, view.thread_id, "SYSTEM", chat.conversation_closed()
    )
    await session.commit()
    return await _item(session, vault, await _case(session, tenant_id, handoff_id))


@router.put("/availability")
async def set_availability(body: Availability, user: InboxUser, session: DbSession) -> Availability:
    await conversations.set_availability(session, user.id, body.is_available)
    await session.commit()
    return Availability(is_available=body.is_available)
