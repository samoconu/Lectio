"""Add student_profiles table for personal academic metadata.

Revision ID: 20261224_0005
Revises: 20261224_0004
Create Date: 2026-12-24
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20261224_0005"
down_revision = "20261224_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "student_profiles",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("full_name", sa.String(length=128), nullable=True),
        sa.Column("student_id", sa.String(length=64), nullable=True),
        sa.Column("concordia_email", sa.String(length=160), nullable=True),
        sa.Column("program", sa.String(length=160), nullable=True),
        sa.Column("advisor_name", sa.String(length=128), nullable=True),
        sa.Column("advisor_email", sa.String(length=160), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("student_profiles")
