"""SQLAlchemy tables of Cléo's own schema. Company data (debts, campaigns) is never stored.

Business tables carry created_at, modified_at and deleted_at. Deleting means setting deleted_at;
unique keys are partial indexes over rows that are not deleted. A database trigger keeps
modified_at current, so hand-written UPDATE statements honor it too.
"""

import uuid
from datetime import datetime, time
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Text,
    Time,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NOT_DELETED = text("deleted_at IS NULL")


class Base(DeclarativeBase):
    metadata = MetaData(schema="cleo")


class Audited:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    modified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )


def _tenant_fk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), ForeignKey("cleo.tenants.id"), index=True)


def _one_of(column: str, values: tuple[str, ...]) -> CheckConstraint:
    allowed = ", ".join(f"'{value}'" for value in values)
    return CheckConstraint(f"{column} IN ({allowed})", name=f"{column}_allowed")


class Tenant(Audited, Base):
    """A company that uses Cléo, with what Cléo says on its behalf."""

    __tablename__ = "tenants"
    __table_args__ = (
        Index("uq_tenants_slug", "slug", unique=True, postgresql_where=NOT_DELETED),
        CheckConstraint("chat_color ~ '^#[0-9A-Fa-f]{6}$'", name="chat_color_hex"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    slug: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, server_default="")
    assistant_name: Mapped[str] = mapped_column(String(60))
    timezone: Mapped[str] = mapped_column(String(64))
    chat_color: Mapped[str] = mapped_column(String(7), server_default="#1D4ED8")
    business_days: Mapped[list[str]] = mapped_column(ARRAY(String(3)))
    opens_at: Mapped[time] = mapped_column(Time)
    closes_at: Mapped[time] = mapped_column(Time)
    phone: Mapped[str] = mapped_column(String(40), server_default="")
    whatsapp: Mapped[str] = mapped_column(String(40), server_default="")
    email: Mapped[str] = mapped_column(String(254), server_default="")
    judicial_contact: Mapped[str] = mapped_column(Text, server_default="")


class FaqEntry(Audited, Base):
    __tablename__ = "faq_entries"
    __table_args__ = (Index("ix_faq_entries_tenant_position", "tenant_id", "position"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer)


class PaymentMethod(Audited, Base):
    __tablename__ = "payment_methods"
    __table_args__ = (Index("ix_payment_methods_tenant_position", "tenant_id", "position"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    name: Mapped[str] = mapped_column(String(120))
    instructions: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer)


class DocumentType(Audited, Base):
    __tablename__ = "document_types"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(60))


class User(Audited, Base):
    """A person who signs in to the platform. Without tenant_id, a member of Cléo's team."""

    __tablename__ = "users"
    __table_args__ = (
        Index("uq_users_email", "email", unique=True, postgresql_where=NOT_DELETED),
        Index(
            "uq_users_tenant_document",
            "tenant_id",
            "document_type",
            "document_number",
            unique=True,
            postgresql_where=NOT_DELETED,
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cleo.tenants.id"), index=True
    )
    first_name: Mapped[str] = mapped_column(String(80))
    paternal_surname: Mapped[str] = mapped_column(String(80))
    maternal_surname: Mapped[str | None] = mapped_column(String(80))
    full_name: Mapped[str] = mapped_column(
        String(242),
        Computed(
            "first_name || ' ' || paternal_surname || coalesce(' ' || maternal_surname, '')",
            persisted=True,
        ),
    )
    document_type: Mapped[str] = mapped_column(ForeignKey("cleo.document_types.code"))
    document_number: Mapped[str] = mapped_column(String(20))
    email: Mapped[str] = mapped_column(String(254))
    is_available: Mapped[bool] = mapped_column(Boolean, server_default="false")


class Credential(Audited, Base):
    """A user's password hash, kept apart so user queries never carry it."""

    __tablename__ = "credentials"
    __table_args__ = (
        Index("uq_credentials_user", "user_id", unique=True, postgresql_where=NOT_DELETED),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("cleo.users.id"))
    password_hash: Mapped[str] = mapped_column(String(255))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Role(Audited, Base):
    __tablename__ = "roles"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(Text)


class UserRole(Audited, Base):
    """Granting a role again clears deleted_at instead of inserting another row."""

    __tablename__ = "user_roles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cleo.users.id"), primary_key=True
    )
    role_code: Mapped[str] = mapped_column(ForeignKey("cleo.roles.code"), primary_key=True)


class TenantApi(Audited, Base):
    """A company API that one of Cléo's tools calls. Its secret is stored encrypted."""

    __tablename__ = "tenant_apis"
    __table_args__ = (
        Index(
            "uq_tenant_apis_tool", "tenant_id", "tool", unique=True, postgresql_where=NOT_DELETED
        ),
        _one_of("visibility", ("PUBLIC", "PRIVATE")),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    tool: Mapped[str] = mapped_column(String(64))
    visibility: Mapped[str] = mapped_column(String(8))
    definition: Mapped[dict[str, Any]] = mapped_column(JSONB)
    secret_ciphertext: Mapped[bytes | None] = mapped_column(LargeBinary)
    is_enabled: Mapped[bool] = mapped_column(Boolean, server_default="true")


class Thread(Audited, Base):
    """One conversation. Every company's conversations share this table."""

    __tablename__ = "threads"
    __table_args__ = (
        Index("ix_threads_tenant_created", "tenant_id", "created_at"),
        _one_of("mode", ("BOT", "ADVISOR", "CLOSED")),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("cleo.tenants.id"))
    customer_ref: Mapped[str | None] = mapped_column(String(128))
    mode: Mapped[str] = mapped_column(String(8), server_default="BOT")
    last_seq: Mapped[int] = mapped_column(Integer, server_default="0")


class Message(Audited, Base):
    """What the customer, Cléo or an advisor wrote, masked. seq orders it within its thread."""

    __tablename__ = "messages"
    __table_args__ = (
        Index("uq_messages_thread_seq", "thread_id", "seq", unique=True),
        _one_of("author", ("CUSTOMER", "BOT", "ADVISOR", "SYSTEM")),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    thread_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("cleo.threads.id"))
    seq: Mapped[int] = mapped_column(Integer)
    author: Mapped[str] = mapped_column(String(8))
    advisor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cleo.users.id")
    )
    text: Mapped[str] = mapped_column(Text)


class Handoff(Audited, Base):
    """A conversation passed to a person: live, or a request to be contacted later."""

    __tablename__ = "handoffs"
    __table_args__ = (
        Index("ix_handoffs_tenant_status", "tenant_id", "status"),
        _one_of("kind", ("LIVE", "CALLBACK")),
        _one_of("status", ("WAITING", "TAKEN", "RETURNED", "CLOSED")),
        CheckConstraint(
            "outcome IS NULL OR outcome IN "
            "('RESOLVED', 'AGREEMENT_REGISTERED', 'NO_RESPONSE', 'OTHER_CHANNEL')",
            name="outcome_allowed",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    thread_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cleo.threads.id"), index=True
    )
    kind: Mapped[str] = mapped_column(String(8))
    reason: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text, server_default="")
    status: Mapped[str] = mapped_column(String(8), server_default="WAITING")
    outcome: Mapped[str | None] = mapped_column(String(24))
    advisor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cleo.users.id")
    )
    taken_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class VaultEntry(Base):
    """A real value hidden from the LLM, encrypted, for one conversation.

    No soft delete: keeping a deleted personal value would defeat the vault's expiry (Ley 29733).
    """

    __tablename__ = "vault_entries"

    thread_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tag: Mapped[str] = mapped_column(String(32), primary_key=True)
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
