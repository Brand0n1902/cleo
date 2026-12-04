"""Create the privacy vault table.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "vault_entries",
        sa.Column("thread_id", sa.String(64), primary_key=True),
        sa.Column("tag", sa.String(32), primary_key=True),
        sa.Column("ciphertext", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        schema="cleo",
    )
    op.create_index("ix_vault_entries_expires_at", "vault_entries", ["expires_at"], schema="cleo")


def downgrade() -> None:
    op.drop_index("ix_vault_entries_expires_at", table_name="vault_entries", schema="cleo")
    op.drop_table("vault_entries", schema="cleo")
