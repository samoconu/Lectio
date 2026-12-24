"""Milestone 2B: flashcards (FSRS), practice_sheets, and course_formula_sheets.

Revision ID: 20261224_0003
Revises: 20261224_0002
Create Date: 2026-12-24
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20261224_0003"
down_revision = "20261224_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "flashcards",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("material_id", sa.Integer(), sa.ForeignKey("materials.id", ondelete="SET NULL"), nullable=True),
        sa.Column("front_markdown", sa.Text(), nullable=False),
        sa.Column("back_markdown", sa.Text(), nullable=False),
        sa.Column("source_citation", sa.String(length=255), nullable=True),
        sa.Column("fsrs_card_json", sa.Text(), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reps", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("lapses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_flashcards_course_id", "flashcards", ["course_id"])
    op.create_index("ix_flashcards_material_id", "flashcards", ["material_id"])
    op.create_index("ix_flashcards_due_at", "flashcards", ["due_at"])

    op.create_table(
        "practice_sheets",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("material_id", sa.Integer(), sa.ForeignKey("materials.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("problems_json", sa.Text(), nullable=False),
        sa.Column("model_name", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_practice_sheets_course_id", "practice_sheets", ["course_id"])
    op.create_index("ix_practice_sheets_material_id", "practice_sheets", ["material_id"])

    op.create_table(
        "course_formula_sheets",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "course_id",
            sa.Integer(),
            sa.ForeignKey("courses.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("content_markdown", sa.Text(), nullable=False),
        sa.Column("source_materials_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("model_name", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_course_formula_sheets_course_id", "course_formula_sheets", ["course_id"])


def downgrade() -> None:
    op.drop_index("ix_course_formula_sheets_course_id", table_name="course_formula_sheets")
    op.drop_table("course_formula_sheets")
    op.drop_index("ix_practice_sheets_material_id", table_name="practice_sheets")
    op.drop_index("ix_practice_sheets_course_id", table_name="practice_sheets")
    op.drop_table("practice_sheets")
    op.drop_index("ix_flashcards_due_at", table_name="flashcards")
    op.drop_index("ix_flashcards_material_id", table_name="flashcards")
    op.drop_index("ix_flashcards_course_id", table_name="flashcards")
    op.drop_table("flashcards")
