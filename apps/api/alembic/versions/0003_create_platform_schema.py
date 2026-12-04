"""Create the platform schema: companies, accounts, integrations and conversations.

Business tables carry created_at, modified_at and deleted_at; a trigger keeps modified_at
current. Catalogs (roles, document types) are inserted here because the platform needs them.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


AUDITED_TABLES = (
    "document_types",
    "roles",
    "tenants",
    "faq_entries",
    "payment_methods",
    "tenant_apis",
    "threads",
    "users",
    "credentials",
    "handoffs",
    "messages",
    "user_roles",
)

ROLES = (
    ("OWNER", "Owner", "Equipo de Cléo: administra todas las empresas"),
    ("ADMIN", "Administrador", "Configura su empresa, sus integraciones y sus usuarios"),
    ("SUPERVISOR", "Supervisor", "Supervisa los casos de los asesores de su empresa"),
    ("ADVISOR", "Asesor", "Atiende los casos derivados por Cléo"),
)

DOCUMENT_TYPES = (
    ("DNI", "DNI"),
    ("FOREIGN_ID", "Carné de extranjería"),
    ("RUC", "RUC"),
    ("PASSPORT", "Pasaporte"),
)


def upgrade() -> None:
    op.create_table(
        "document_types",
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "modified_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("code"),
        schema="cleo",
    )
    op.create_table(
        "roles",
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "modified_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("code"),
        schema="cleo",
    )
    op.create_table(
        "tenants",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("assistant_name", sa.String(length=60), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("chat_color", sa.String(length=7), server_default="#1D4ED8", nullable=False),
        sa.Column("business_days", postgresql.ARRAY(sa.String(length=3)), nullable=False),
        sa.Column("opens_at", sa.Time(), nullable=False),
        sa.Column("closes_at", sa.Time(), nullable=False),
        sa.Column("phone", sa.String(length=40), server_default="", nullable=False),
        sa.Column("whatsapp", sa.String(length=40), server_default="", nullable=False),
        sa.Column("email", sa.String(length=254), server_default="", nullable=False),
        sa.Column("judicial_contact", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "modified_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("chat_color ~ '^#[0-9A-Fa-f]{6}$'", name="chat_color_hex"),
        sa.PrimaryKeyConstraint("id"),
        schema="cleo",
    )
    op.create_index(
        "uq_tenants_slug",
        "tenants",
        ["slug"],
        unique=True,
        schema="cleo",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "faq_entries",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "modified_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["cleo.tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="cleo",
    )
    op.create_index(
        op.f("ix_cleo_faq_entries_tenant_id"),
        "faq_entries",
        ["tenant_id"],
        unique=False,
        schema="cleo",
    )
    op.create_index(
        "ix_faq_entries_tenant_position",
        "faq_entries",
        ["tenant_id", "position"],
        unique=False,
        schema="cleo",
    )
    op.create_table(
        "payment_methods",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "modified_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["cleo.tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="cleo",
    )
    op.create_index(
        op.f("ix_cleo_payment_methods_tenant_id"),
        "payment_methods",
        ["tenant_id"],
        unique=False,
        schema="cleo",
    )
    op.create_index(
        "ix_payment_methods_tenant_position",
        "payment_methods",
        ["tenant_id", "position"],
        unique=False,
        schema="cleo",
    )
    op.create_table(
        "tenant_apis",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("tool", sa.String(length=64), nullable=False),
        sa.Column("visibility", sa.String(length=8), nullable=False),
        sa.Column("definition", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("secret_ciphertext", sa.LargeBinary(), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "modified_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("visibility IN ('PUBLIC', 'PRIVATE')", name="visibility_allowed"),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["cleo.tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="cleo",
    )
    op.create_index(
        op.f("ix_cleo_tenant_apis_tenant_id"),
        "tenant_apis",
        ["tenant_id"],
        unique=False,
        schema="cleo",
    )
    op.create_index(
        "uq_tenant_apis_tool",
        "tenant_apis",
        ["tenant_id", "tool"],
        unique=True,
        schema="cleo",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "threads",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("customer_ref", sa.String(length=128), nullable=True),
        sa.Column("mode", sa.String(length=8), server_default="BOT", nullable=False),
        sa.Column("last_seq", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "modified_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("mode IN ('BOT', 'ADVISOR', 'CLOSED')", name="mode_allowed"),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["cleo.tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="cleo",
    )
    op.create_index(
        "ix_threads_tenant_created",
        "threads",
        ["tenant_id", "created_at"],
        unique=False,
        schema="cleo",
    )
    op.create_table(
        "users",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=True),
        sa.Column("first_name", sa.String(length=80), nullable=False),
        sa.Column("paternal_surname", sa.String(length=80), nullable=False),
        sa.Column("maternal_surname", sa.String(length=80), nullable=True),
        sa.Column(
            "full_name",
            sa.String(length=242),
            sa.Computed(
                "first_name || ' ' || paternal_surname || coalesce(' ' || maternal_surname, '')",
                persisted=True,
            ),
            nullable=False,
        ),
        sa.Column("document_type", sa.String(length=16), nullable=False),
        sa.Column("document_number", sa.String(length=20), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("is_available", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "modified_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["document_type"],
            ["cleo.document_types.code"],
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["cleo.tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="cleo",
    )
    op.create_index(
        op.f("ix_cleo_users_tenant_id"), "users", ["tenant_id"], unique=False, schema="cleo"
    )
    op.create_index(
        "uq_users_email",
        "users",
        ["email"],
        unique=True,
        schema="cleo",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_users_tenant_document",
        "users",
        ["tenant_id", "document_type", "document_number"],
        unique=True,
        schema="cleo",
        postgresql_where=sa.text("deleted_at IS NULL"),
        postgresql_nulls_not_distinct=True,
    )
    op.create_table(
        "credentials",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "modified_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["cleo.users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="cleo",
    )
    op.create_index(
        "uq_credentials_user",
        "credentials",
        ["user_id"],
        unique=True,
        schema="cleo",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "handoffs",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("thread_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=8), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), server_default="", nullable=False),
        sa.Column("status", sa.String(length=8), server_default="WAITING", nullable=False),
        sa.Column("outcome", sa.String(length=24), nullable=True),
        sa.Column("advisor_id", sa.UUID(), nullable=True),
        sa.Column("taken_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "modified_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("kind IN ('LIVE', 'CALLBACK')", name="kind_allowed"),
        sa.CheckConstraint(
            "outcome IS NULL OR outcome IN "
            "('RESOLVED', 'AGREEMENT_REGISTERED', 'NO_RESPONSE', 'OTHER_CHANNEL')",
            name="outcome_allowed",
        ),
        sa.CheckConstraint(
            "status IN ('WAITING', 'TAKEN', 'RETURNED', 'CLOSED')", name="status_allowed"
        ),
        sa.ForeignKeyConstraint(
            ["advisor_id"],
            ["cleo.users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["cleo.tenants.id"],
        ),
        sa.ForeignKeyConstraint(
            ["thread_id"],
            ["cleo.threads.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="cleo",
    )
    op.create_index(
        op.f("ix_cleo_handoffs_tenant_id"), "handoffs", ["tenant_id"], unique=False, schema="cleo"
    )
    op.create_index(
        op.f("ix_cleo_handoffs_thread_id"), "handoffs", ["thread_id"], unique=False, schema="cleo"
    )
    op.create_index(
        "ix_handoffs_tenant_status",
        "handoffs",
        ["tenant_id", "status"],
        unique=False,
        schema="cleo",
    )
    op.create_table(
        "messages",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("thread_id", sa.UUID(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("author", sa.String(length=8), nullable=False),
        sa.Column("advisor_id", sa.UUID(), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "modified_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "author IN ('CUSTOMER', 'BOT', 'ADVISOR', 'SYSTEM')", name="author_allowed"
        ),
        sa.ForeignKeyConstraint(
            ["advisor_id"],
            ["cleo.users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["thread_id"],
            ["cleo.threads.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="cleo",
    )
    op.create_index(
        "uq_messages_thread_seq", "messages", ["thread_id", "seq"], unique=True, schema="cleo"
    )
    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("role_code", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "modified_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["role_code"],
            ["cleo.roles.code"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["cleo.users.id"],
        ),
        sa.PrimaryKeyConstraint("user_id", "role_code"),
        schema="cleo",
    )

    # In the database, not the ORM, so hand-written UPDATE statements keep it current too.
    op.execute(
        """
        CREATE FUNCTION cleo.touch_modified_at() RETURNS trigger AS $$
        BEGIN
            NEW.modified_at = now();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    for table in AUDITED_TABLES:
        op.execute(
            f"CREATE TRIGGER {table}_touch_modified_at BEFORE UPDATE ON cleo.{table} "
            "FOR EACH ROW EXECUTE FUNCTION cleo.touch_modified_at()"
        )

    roles = sa.table("roles", sa.column("code"), sa.column("name"), sa.column("description"))
    roles.schema = "cleo"
    op.bulk_insert(roles, [{"code": c, "name": n, "description": d} for c, n, d in ROLES])
    document_types = sa.table("document_types", sa.column("code"), sa.column("name"))
    document_types.schema = "cleo"
    op.bulk_insert(document_types, [{"code": c, "name": n} for c, n in DOCUMENT_TYPES])


def downgrade() -> None:
    op.drop_table("user_roles", schema="cleo")
    op.drop_index("uq_messages_thread_seq", table_name="messages", schema="cleo")
    op.drop_table("messages", schema="cleo")
    op.drop_index("ix_handoffs_tenant_status", table_name="handoffs", schema="cleo")
    op.drop_index(op.f("ix_cleo_handoffs_thread_id"), table_name="handoffs", schema="cleo")
    op.drop_index(op.f("ix_cleo_handoffs_tenant_id"), table_name="handoffs", schema="cleo")
    op.drop_table("handoffs", schema="cleo")
    op.drop_index(
        "uq_credentials_user",
        table_name="credentials",
        schema="cleo",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.drop_table("credentials", schema="cleo")
    op.drop_index(
        "uq_users_tenant_document",
        table_name="users",
        schema="cleo",
        postgresql_where=sa.text("deleted_at IS NULL"),
        postgresql_nulls_not_distinct=True,
    )
    op.drop_index(
        "uq_users_email",
        table_name="users",
        schema="cleo",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.drop_index(op.f("ix_cleo_users_tenant_id"), table_name="users", schema="cleo")
    op.drop_table("users", schema="cleo")
    op.drop_index("ix_threads_tenant_created", table_name="threads", schema="cleo")
    op.drop_table("threads", schema="cleo")
    op.drop_index(
        "uq_tenant_apis_tool",
        table_name="tenant_apis",
        schema="cleo",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.drop_index(op.f("ix_cleo_tenant_apis_tenant_id"), table_name="tenant_apis", schema="cleo")
    op.drop_table("tenant_apis", schema="cleo")
    op.drop_index("ix_payment_methods_tenant_position", table_name="payment_methods", schema="cleo")
    op.drop_index(
        op.f("ix_cleo_payment_methods_tenant_id"), table_name="payment_methods", schema="cleo"
    )
    op.drop_table("payment_methods", schema="cleo")
    op.drop_index("ix_faq_entries_tenant_position", table_name="faq_entries", schema="cleo")
    op.drop_index(op.f("ix_cleo_faq_entries_tenant_id"), table_name="faq_entries", schema="cleo")
    op.drop_table("faq_entries", schema="cleo")
    op.drop_index(
        "uq_tenants_slug",
        table_name="tenants",
        schema="cleo",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.drop_table("tenants", schema="cleo")
    op.drop_table("roles", schema="cleo")
    op.drop_table("document_types", schema="cleo")
    op.execute("DROP FUNCTION cleo.touch_modified_at()")
