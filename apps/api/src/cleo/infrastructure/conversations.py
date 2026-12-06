"""Queries for threads, messages and handoffs. Deleted rows never count.

Concurrency (docs/arquitectura/concurrencia_y_escalabilidad.md §3): one message at a time per
thread (advisory lock, mode read after it), seq assigned by the database, atomic take.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import ColumnElement, Row, Select, UnaryExpression, func, select, text, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from cleo.application.chat import ChatMessage
from cleo.infrastructure.models import Handoff, Message, Thread, User

Tab = Literal["waiting", "callbacks", "mine", "closed_today"]


@dataclass(frozen=True)
class ThreadState:
    id: UUID
    tenant_id: UUID
    customer_ref: str | None
    mode: str


@dataclass(frozen=True)
class HandoffView:
    id: UUID
    thread_id: UUID
    kind: str
    status: str
    reason: str
    summary: str
    customer_ref: str | None
    created_at: datetime
    taken_at: datetime | None
    ended_at: datetime | None
    outcome: str | None
    advisor_id: UUID | None
    advisor_name: str | None


async def create_thread(session: AsyncSession, tenant_id: UUID, customer_ref: str | None) -> UUID:
    thread = Thread(tenant_id=tenant_id, customer_ref=customer_ref)
    session.add(thread)
    await session.flush()
    return thread.id


async def get_thread(session: AsyncSession, thread_id: UUID) -> ThreadState | None:
    row = (
        await session.execute(
            select(Thread.id, Thread.tenant_id, Thread.customer_ref, Thread.mode).where(
                Thread.id == thread_id, Thread.deleted_at.is_(None)
            )
        )
    ).first()
    return ThreadState(row.id, row.tenant_id, row.customer_ref, row.mode) if row else None


async def lock_thread(session: AsyncSession, thread_id: UUID) -> ThreadState | None:
    """Wait for this thread's turn (until the transaction ends), then read its current state."""
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:id, 0))"), {"id": str(thread_id)}
    )
    return await get_thread(session, thread_id)


async def set_customer_ref(session: AsyncSession, thread_id: UUID, customer_ref: str) -> None:
    await session.execute(
        update(Thread).where(Thread.id == thread_id).values(customer_ref=customer_ref)
    )


async def set_mode(session: AsyncSession, thread_id: UUID, mode: str) -> None:
    await session.execute(update(Thread).where(Thread.id == thread_id).values(mode=mode))


async def append_message(
    session: AsyncSession,
    thread_id: UUID,
    author: str,
    text_: str,
    advisor_id: UUID | None = None,
    advisor_name: str | None = None,
) -> ChatMessage:
    """Add a message with the next seq of its thread. The row lock orders concurrent writers."""
    seq = (
        await session.execute(
            update(Thread)
            .where(Thread.id == thread_id)
            .values(last_seq=Thread.last_seq + 1)
            .returning(Thread.last_seq)
        )
    ).scalar_one()
    message = Message(
        thread_id=thread_id, seq=seq, author=author, advisor_id=advisor_id, text=text_
    )
    session.add(message)
    await session.flush()
    await session.refresh(message, ["created_at"])
    return ChatMessage(seq, author, text_, message.created_at, advisor_name)


async def list_messages(
    session: AsyncSession, thread_id: UUID, after_seq: int = 0
) -> list[ChatMessage]:
    rows = await session.execute(
        select(Message.seq, Message.author, Message.text, Message.created_at, User.first_name)
        .outerjoin(User, User.id == Message.advisor_id)
        .where(
            Message.thread_id == thread_id, Message.seq > after_seq, Message.deleted_at.is_(None)
        )
        .order_by(Message.seq)
    )
    return [ChatMessage(r.seq, r.author, r.text, r.created_at, r.first_name) for r in rows]


async def last_customer_texts(session: AsyncSession, thread_ids: list[UUID]) -> dict[UUID, str]:
    """The latest customer message of each thread (masked), for the inbox rows."""
    if not thread_ids:
        return {}
    rows = await session.execute(
        select(Message.thread_id, Message.text)
        .ext(distinct_on(Message.thread_id))
        .where(
            Message.thread_id.in_(thread_ids),
            Message.author == "CUSTOMER",
            Message.deleted_at.is_(None),
        )
        .order_by(Message.thread_id, Message.seq.desc())
    )
    return {r.thread_id: r.text for r in rows}


async def someone_available(session: AsyncSession, tenant_id: UUID) -> bool:
    found = await session.scalar(
        select(User.id)
        .where(User.tenant_id == tenant_id, User.is_available, User.deleted_at.is_(None))
        .limit(1)
    )
    return found is not None


async def is_available(session: AsyncSession, user_id: UUID) -> bool:
    return bool(await session.scalar(select(User.is_available).where(User.id == user_id)))


async def set_availability(session: AsyncSession, user_id: UUID, available: bool) -> None:
    await session.execute(update(User).where(User.id == user_id).values(is_available=available))


async def create_handoff(
    session: AsyncSession, tenant_id: UUID, thread_id: UUID, kind: str, reason: str
) -> UUID:
    handoff = Handoff(tenant_id=tenant_id, thread_id=thread_id, kind=kind, reason=reason)
    session.add(handoff)
    await session.flush()
    return handoff.id


def _views() -> Select[Handoff, str | None, str]:
    return (
        select(Handoff, Thread.customer_ref, User.full_name)
        .join(Thread, Thread.id == Handoff.thread_id)
        .outerjoin(User, User.id == Handoff.advisor_id)
        .where(Handoff.deleted_at.is_(None), Thread.deleted_at.is_(None))
    )


def _to_view(row: Row[Handoff, str | None, str]) -> HandoffView:
    handoff, customer_ref, advisor_name = row
    return HandoffView(
        id=handoff.id,
        thread_id=handoff.thread_id,
        kind=handoff.kind,
        status=handoff.status,
        reason=handoff.reason,
        summary=handoff.summary,
        customer_ref=customer_ref,
        created_at=handoff.created_at,
        taken_at=handoff.taken_at,
        ended_at=handoff.ended_at,
        outcome=handoff.outcome,
        advisor_id=handoff.advisor_id,
        advisor_name=advisor_name,
    )


async def get_handoff(
    session: AsyncSession, tenant_id: UUID, handoff_id: UUID
) -> HandoffView | None:
    row = (
        await session.execute(
            _views()
            .where(Handoff.id == handoff_id, Handoff.tenant_id == tenant_id)
            .execution_options(populate_existing=True)
        )
    ).first()
    return _to_view(row) if row else None


async def open_handoff_of(session: AsyncSession, thread_id: UUID) -> HandoffView | None:
    """The thread's handoff still waiting or being attended, if any."""
    row = (
        await session.execute(
            _views()
            .where(Handoff.thread_id == thread_id, Handoff.status.in_(("WAITING", "TAKEN")))
            .order_by(Handoff.created_at.desc())
            .limit(1)
            .execution_options(populate_existing=True)
        )
    ).first()
    return _to_view(row) if row else None


async def take_handoff(
    session: AsyncSession, tenant_id: UUID, handoff_id: UUID, advisor_id: UUID
) -> bool:
    """Atomic take: only one advisor changes WAITING to TAKEN. False if someone else did."""
    taken = await session.scalar(
        update(Handoff)
        .where(
            Handoff.id == handoff_id,
            Handoff.tenant_id == tenant_id,
            Handoff.status == "WAITING",
            Handoff.deleted_at.is_(None),
        )
        .values(status="TAKEN", advisor_id=advisor_id, taken_at=func.now())
        .returning(Handoff.id)
        .execution_options(synchronize_session=False)
    )
    return taken is not None


async def end_handoff(
    session: AsyncSession, handoff_id: UUID, status: str, outcome: str | None = None
) -> None:
    await session.execute(
        update(Handoff)
        .where(Handoff.id == handoff_id)
        .values(status=status, outcome=outcome, ended_at=func.now())
        .execution_options(synchronize_session=False)
    )


def _tab_filter(tab: Tab, user_id: UUID, day_start: datetime) -> list[ColumnElement[bool]]:
    if tab == "waiting":
        return [Handoff.status == "WAITING", Handoff.kind == "LIVE"]
    if tab == "callbacks":
        return [Handoff.status == "WAITING", Handoff.kind == "CALLBACK"]
    if tab == "mine":
        return [Handoff.status == "TAKEN", Handoff.advisor_id == user_id]
    return [Handoff.status.in_(("RETURNED", "CLOSED")), Handoff.ended_at >= day_start]


_ORDER: dict[Tab, UnaryExpression[Any]] = {
    "waiting": Handoff.created_at.asc(),
    "callbacks": Handoff.created_at.asc(),
    "mine": Handoff.taken_at.asc(),
    "closed_today": Handoff.ended_at.desc(),
}


async def list_handoffs(
    session: AsyncSession, tenant_id: UUID, tab: Tab, user_id: UUID, day_start: datetime
) -> list[HandoffView]:
    rows = await session.execute(
        _views()
        .where(Handoff.tenant_id == tenant_id, *_tab_filter(tab, user_id, day_start))
        .order_by(_ORDER[tab])
        .limit(200)
        .execution_options(populate_existing=True)
    )
    return [_to_view(row) for row in rows]


async def count_handoffs(
    session: AsyncSession, tenant_id: UUID, user_id: UUID, day_start: datetime
) -> dict[str, int]:
    tabs: tuple[Tab, ...] = ("waiting", "callbacks", "mine", "closed_today")
    row = (
        await session.execute(
            select(
                *(
                    func.count().filter(*_tab_filter(tab, user_id, day_start)).label(tab)
                    for tab in tabs
                )
            )
            .select_from(Handoff)
            .join(Thread, Thread.id == Handoff.thread_id)
            .where(
                Handoff.tenant_id == tenant_id,
                Handoff.deleted_at.is_(None),
                Thread.deleted_at.is_(None),
            )
        )
    ).one()
    return {tab: int(getattr(row, tab)) for tab in tabs}
