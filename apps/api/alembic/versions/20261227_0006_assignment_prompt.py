"""Add assignment_prompt column to material_insights for cached reference study prompts.

Revision ID: 20261227_0006
Revises: 20261224_0005
Create Date: 2026-12-27
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20261227_0006"
down_revision = "20261224_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("material_insights", sa.Column("assignment_prompt", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("material_insights", "assignment_prompt")
