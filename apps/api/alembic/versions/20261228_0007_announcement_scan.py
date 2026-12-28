"""Add scanned_at column to announcements for idempotent deadline scanning.

Revision ID: 20261228_0007
Revises: 20261227_0006
Create Date: 2026-12-28
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20261228_0007"
down_revision = "20261227_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("announcements", sa.Column("scanned_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("announcements", "scanned_at")
