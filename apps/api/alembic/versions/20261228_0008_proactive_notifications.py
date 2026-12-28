"""Add notification_settings and notification_logs tables for proactive alerts.

Revision ID: 20261228_0008
Revises: 20261228_0007
Create Date: 2026-12-28
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20261228_0008"
down_revision = "20261228_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "notification_settings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("discord_webhook_url", sa.Text(), nullable=True),
        sa.Column(
            "app_public_url",
            sa.String(length=255),
            nullable=False,
            server_default="https://lectio.myjumplog.com",
        ),
        sa.Column("notify_new_assignments", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notify_new_announcements", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notify_deadline_24h", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notify_morning_brief", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("auto_scan_announcements", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("morning_brief_hour", sa.Integer(), nullable=False, server_default="8"),
        sa.Column("quiet_start_hour", sa.Integer(), nullable=False, server_default="23"),
        sa.Column("quiet_end_hour", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="America/Toronto"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "notification_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("event_key", sa.String(length=255), nullable=False, unique=True),
        sa.Column("channel", sa.String(length=32), nullable=False, server_default="discord"),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="sent"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_notification_logs_event_key", "notification_logs", ["event_key"])


def downgrade() -> None:
    op.drop_index("ix_notification_logs_event_key", table_name="notification_logs")
    op.drop_table("notification_logs")
    op.drop_table("notification_settings")
