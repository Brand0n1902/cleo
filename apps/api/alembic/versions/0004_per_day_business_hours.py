"""Business hours per day: one JSONB list replaces business_days, opens_at and closes_at.

Each listed day keeps the opening and closing time the company had.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tenants",
        sa.Column("business_hours", postgresql.JSONB(), server_default="[]", nullable=False),
        schema="cleo",
    )
    op.execute(
        """
        UPDATE cleo.tenants SET business_hours = (
            SELECT coalesce(jsonb_agg(jsonb_build_object(
                'day', day, 'opens', opens_at::text, 'closes', closes_at::text) ORDER BY n), '[]')
            FROM unnest(business_days) WITH ORDINALITY AS d(day, n)
        )
        """
    )
    for column in ("business_days", "opens_at", "closes_at"):
        op.drop_column("tenants", column, schema="cleo")


def downgrade() -> None:
    # Days with different hours are lost: every day takes the first day's hours.
    op.add_column(
        "tenants",
        sa.Column("business_days", postgresql.ARRAY(sa.String(3)), server_default="{}"),
        schema="cleo",
    )
    op.add_column(
        "tenants", sa.Column("opens_at", sa.Time(), server_default="09:00"), schema="cleo"
    )
    op.add_column(
        "tenants", sa.Column("closes_at", sa.Time(), server_default="18:00"), schema="cleo"
    )
    op.execute(
        """
        UPDATE cleo.tenants SET
            business_days = ARRAY(SELECT h->>'day' FROM jsonb_array_elements(business_hours) h),
            opens_at = coalesce((business_hours->0->>'opens')::time, '09:00'),
            closes_at = coalesce((business_hours->0->>'closes')::time, '18:00')
        """
    )
    for column in ("business_days", "opens_at", "closes_at"):
        op.alter_column("tenants", column, server_default=None, nullable=False, schema="cleo")
    op.drop_column("tenants", "business_hours", schema="cleo")
