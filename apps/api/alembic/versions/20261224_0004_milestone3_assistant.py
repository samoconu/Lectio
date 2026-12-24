"""Milestone 3: assistant_messages table for grounded Q&A and email drafting.

Revision ID: 20261224_0004
Revises: 20261224_0003
Create Date: 2026-12-24
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20261224_0004"
down_revision = "20261224_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assistant_messages",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="SET NULL"), nullable=True),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("mode", sa.String(length=24), nullable=False, server_default="qa"),
        sa.Column("content_markdown", sa.Text(), nullable=False),
        sa.Column("email_draft_json", sa.Text(), nullable=True),
        sa.Column("citations_json", sa.Text(), nullable=True),
        sa.Column("model_name", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_assistant_messages_course_id", "assistant_messages", ["course_id"])
    op.create_index("ix_assistant_messages_created_at", "assistant_messages", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_assistant_messages_created_at", table_name="assistant_messages")
    op.drop_index("ix_assistant_messages_course_id", table_name="assistant_messages")
    op.drop_table("assistant_messages")
