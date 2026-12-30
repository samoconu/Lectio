"""Add class_sessions table for recurring weekly timetable and Google Calendar export.

Revision ID: 20261230_0009
Revises: 20261228_0008
Create Date: 2026-12-30
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20261230_0009"
down_revision = "20261228_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "class_sessions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("course_code", sa.String(length=64), nullable=False),
        sa.Column("course_title", sa.String(length=255), nullable=True),
        sa.Column("section", sa.String(length=64), nullable=True),
        sa.Column("component", sa.String(length=32), nullable=False, server_default="Lecture"),
        sa.Column("day_of_week", sa.Integer(), nullable=True),
        sa.Column("start_time", sa.String(length=8), nullable=True),
        sa.Column("end_time", sa.String(length=8), nullable=True),
        sa.Column("location", sa.String(length=128), nullable=True),
        sa.Column("term", sa.String(length=64), nullable=False, server_default="Winter 2027"),
        sa.Column("start_date", sa.String(length=16), nullable=False),
        sa.Column("end_date", sa.String(length=16), nullable=False),
        sa.Column("excluded_dates_json", sa.Text(), nullable=True),
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="America/Toronto"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_class_sessions_course_code", "class_sessions", ["course_code"])
    op.create_index("ix_class_sessions_term", "class_sessions", ["term"])


def downgrade() -> None:
    op.drop_index("ix_class_sessions_term", table_name="class_sessions")
    op.drop_index("ix_class_sessions_course_code", table_name="class_sessions")
    op.drop_table("class_sessions")
