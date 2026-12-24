"""Milestone 2A: course study_mode, deadline citations, and material_insights table.

Revision ID: 20261224_0002
Revises: 20261223_0001
Create Date: 2026-12-24
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20261224_0002"
down_revision = "20261223_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "courses",
        sa.Column("study_mode", sa.String(length=32), nullable=False, server_default="balanced"),
    )
    op.add_column(
        "deadlines",
        sa.Column("source_citation", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "deadlines",
        sa.Column("confidence", sa.Float(), nullable=True),
    )

    op.create_table(
        "material_insights",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "material_id",
            sa.Integer(),
            sa.ForeignKey("materials.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("content_sha256", sa.String(length=64), nullable=True),
        sa.Column("doc_type_classified", sa.String(length=32), nullable=False, server_default="unclassified"),
        sa.Column("summary_markdown", sa.Text(), nullable=False),
        sa.Column("key_topics_json", sa.Text(), nullable=True),
        sa.Column("extracted_deadlines_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("model_name", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_material_insights_material_id", "material_insights", ["material_id"])


def downgrade() -> None:
    op.drop_index("ix_material_insights_material_id", table_name="material_insights")
    op.drop_table("material_insights")
    op.drop_column("deadlines", "confidence")
    op.drop_column("deadlines", "source_citation")
    op.drop_column("courses", "study_mode")
