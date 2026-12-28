from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.domains.ai.announcement_scanner import scan_announcements_for_deadlines
from app.models import Announcement, Deadline, Material, NotificationLog, NotificationSettings, utcnow

logger = logging.getLogger(__name__)

COLOR_CHARCOAL = 0x1D1D1F
COLOR_RED = 0xC82829
COLOR_AMBER = 0xB45309
COLOR_GREEN = 0x15803D


@dataclass
class FocusItem:
    category: str  # "urgent_deadline" | "upcoming_deadline" | "pending_confirmation" | "new_assignment"
    title: str
    course_shortname: str | None
    detail: str
    due_at: datetime | None = None
    course_id: int | None = None


@dataclass
class TodaysFocus:
    date_label: str
    items: list[FocusItem] = field(default_factory=list)


def get_or_default_notification_settings(db: Session) -> NotificationSettings:
    row = db.scalar(select(NotificationSettings).limit(1))
    if row is not None:
        return row
    return NotificationSettings(
        discord_webhook_url=None,
        app_public_url="https://lectio.myjumplog.com",
        notify_new_assignments=True,
        notify_new_announcements=True,
        notify_deadline_24h=True,
        notify_morning_brief=False,
        auto_scan_announcements=True,
        morning_brief_hour=8,
        quiet_start_hour=23,
        quiet_end_hour=7,
        timezone="America/Toronto",
        updated_at=utcnow(),
    )


def _get_local_now(tz_name: str, now_utc: datetime | None = None) -> datetime:
    base = now_utc or datetime.now(timezone.utc)
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = timezone.utc
    return base.astimezone(tz)


def is_quiet_hours(settings: NotificationSettings, now_utc: datetime | None = None) -> bool:
    local_hour = _get_local_now(settings.timezone, now_utc).hour
    start = settings.quiet_start_hour
    end = settings.quiet_end_hour
    if start == end:
        return False
    if start < end:
        return start <= local_hour < end
    # Overnight wrap (e.g. 23 -> 7)
    return local_hour >= start or local_hour < end


def send_discord_embed(
    webhook_url: str,
    title: str,
    description: str,
    url: str | None = None,
    color: int = COLOR_CHARCOAL,
    fields: list[dict[str, object]] | None = None,
) -> None:
    embed: dict[str, object] = {
        "title": title[:256],
        "description": description[:3900],
        "color": color,
        "footer": {"text": "Lectio · Concordia Academic Assistant"},
    }
    if url:
        embed["url"] = url
    if fields:
        embed["fields"] = fields[:10]

    payload = {"username": "Lectio", "embeds": [embed]}
    with httpx.Client(timeout=12.0) as client:
        resp = client.post(webhook_url, json=payload)
        resp.raise_for_status()


def send_deduplicated_alert(
    db: Session,
    settings: NotificationSettings,
    event_key: str,
    title: str,
    description: str,
    color: int = COLOR_CHARCOAL,
    fields: list[dict[str, object]] | None = None,
    ignore_quiet_hours: bool = False,
) -> bool:
    """Send a Discord webhook alert once per unique event_key, respecting quiet hours."""
    webhook = (settings.discord_webhook_url or "").strip()
    if not webhook:
        return False
    if not ignore_quiet_hours and is_quiet_hours(settings):
        return False

    already = db.scalar(select(NotificationLog).where(NotificationLog.event_key == event_key))
    if already is not None:
        return False

    status = "sent"
    err_msg: str | None = None
    try:
        send_discord_embed(
            webhook_url=webhook,
            title=title,
            description=description,
            url=settings.app_public_url,
            color=color,
            fields=fields,
        )
    except Exception as exc:
        status = "failed"
        err_msg = str(exc)[:500]
        logger.warning("Discord notification failed for %s: %s", event_key, exc)

    db.add(
        NotificationLog(
            event_key=event_key,
            channel="discord",
            title=title[:255],
            status=status,
            error_message=err_msg,
            sent_at=utcnow(),
        )
    )
    db.commit()
    return status == "sent"


def send_test_notification(db: Session) -> None:
    settings = get_or_default_notification_settings(db)
    webhook = (settings.discord_webhook_url or "").strip()
    if not webhook:
        raise RuntimeError("Save a Discord Webhook URL first before sending a test notification.")
    send_discord_embed(
        webhook_url=webhook,
        title="Lectio Notifications Connected",
        description="Your Concordia academic alerts (new assignments, announcements, 24h deadlines, and optional morning focus) are live.",
        url=settings.app_public_url,
        color=COLOR_GREEN,
    )


def build_todays_focus(db: Session, now_utc: datetime | None = None) -> TodaysFocus:
    """Deterministic daily action list (deadlines within 72h, pending confirmations, newly posted assignments)."""
    settings = get_or_default_notification_settings(db)
    now = now_utc or datetime.now(timezone.utc)
    local_now = _get_local_now(settings.timezone, now)
    date_label = local_now.strftime("%A, %b %d")

    items: list[FocusItem] = []

    # 1. Confirmed unmuted deadlines due within next 72 hours
    horizon_72h = now + timedelta(hours=72)
    due_soon = list(
        db.scalars(
            select(Deadline)
            .options(selectinload(Deadline.course))
            .where(
                Deadline.status == "confirmed",
                Deadline.is_muted.is_(False),
                Deadline.due_at >= now,
                Deadline.due_at <= horizon_72h,
            )
            .order_by(Deadline.due_at.asc())
            .limit(10)
        )
    )
    for d in due_soon:
        due = d.due_at if d.due_at.tzinfo else d.due_at.replace(tzinfo=timezone.utc)
        hours_left = max(1, int((due - now).total_seconds() // 3600))
        cat = "urgent_deadline" if hours_left <= 24 else "upcoming_deadline"
        detail = f"Due in {hours_left}h" if hours_left < 24 else f"Due in {max(1, round(hours_left / 24))}d"
        items.append(
            FocusItem(
                category=cat,
                title=d.title,
                course_shortname=d.course.shortname if d.course else None,
                detail=detail,
                due_at=due,
                course_id=d.course_id,
            )
        )

    # 2. Pending AI-extracted deadlines waiting in Confirmation Inbox
    pending = list(
        db.scalars(
            select(Deadline)
            .options(selectinload(Deadline.course))
            .where(Deadline.status == "pending_confirmation", Deadline.is_muted.is_(False))
            .order_by(Deadline.due_at.asc())
            .limit(5)
        )
    )
    for p in pending:
        items.append(
            FocusItem(
                category="pending_confirmation",
                title=p.title,
                course_shortname=p.course.shortname if p.course else None,
                detail=f"Needs confirmation ({p.source_citation or p.source_type})",
                due_at=p.due_at,
                course_id=p.course_id,
            )
        )

    # 3. Newly uploaded assignment files in the last 7 days
    recent_cutoff = now - timedelta(days=7)
    new_assign_files = list(
        db.scalars(
            select(Material)
            .options(selectinload(Material.course))
            .where(Material.doc_type == "assignment", Material.created_at >= recent_cutoff)
            .order_by(Material.created_at.desc())
            .limit(5)
        )
    )
    for m in new_assign_files:
        items.append(
            FocusItem(
                category="new_assignment",
                title=m.filename,
                course_shortname=m.course.shortname if m.course else None,
                detail="Recently posted assignment material",
                course_id=m.course_id,
            )
        )

    return TodaysFocus(date_label=date_label, items=items)


def check_and_send_deadline_reminders(db: Session, now_utc: datetime | None = None) -> int:
    """Send 1 deduplicated alert when a confirmed, unmuted deadline is within 24 hours."""
    settings = get_or_default_notification_settings(db)
    if not settings.notify_deadline_24h or not settings.discord_webhook_url:
        return 0

    now = now_utc or datetime.now(timezone.utc)
    window_end = now + timedelta(hours=24)
    upcoming = list(
        db.scalars(
            select(Deadline)
            .options(selectinload(Deadline.course))
            .where(
                Deadline.status == "confirmed",
                Deadline.is_muted.is_(False),
                Deadline.due_at >= now,
                Deadline.due_at <= window_end,
            )
            .order_by(Deadline.due_at.asc())
        )
    )

    sent = 0
    for d in upcoming:
        due = d.due_at if d.due_at.tzinfo else d.due_at.replace(tzinfo=timezone.utc)
        hours_left = max(1, int((due - now).total_seconds() // 3600))
        code = d.course.shortname if d.course else "General"
        local_due = _get_local_now(settings.timezone, due).strftime("%a %b %d, %I:%M %p")
        ok = send_deduplicated_alert(
            db=db,
            settings=settings,
            event_key=f"deadline:{d.id}:24h",
            title=f"Due in {hours_left}h · {d.title}",
            description=f"**{code}** — due **{local_due}**.",
            color=COLOR_RED if hours_left <= 6 else COLOR_AMBER,
        )
        if ok:
            sent += 1
    return sent


def check_and_send_morning_brief(db: Session, now_utc: datetime | None = None) -> bool:
    """Send a concise 8 AM focus ping if (and only if) there are items to work on today."""
    settings = get_or_default_notification_settings(db)
    if not settings.notify_morning_brief or not settings.discord_webhook_url:
        return False

    now = now_utc or datetime.now(timezone.utc)
    local_now = _get_local_now(settings.timezone, now)
    if local_now.hour != settings.morning_brief_hour:
        return False

    focus = build_todays_focus(db, now)
    if not focus.items:
        return False

    lines = []
    for item in focus.items[:6]:
        prefix = f"[{item.course_shortname}] " if item.course_shortname else ""
        lines.append(f"• **{prefix}{item.title}** — {item.detail}")

    return send_deduplicated_alert(
        db=db,
        settings=settings,
        event_key=f"morning_brief:{local_now.strftime('%Y-%m-%d')}",
        title=f"Today's Focus · {focus.date_label}",
        description="\n".join(lines),
        color=COLOR_CHARCOAL,
        ignore_quiet_hours=True,
    )


def handle_post_sync_notifications(
    db: Session,
    new_assignment_titles: list[str],
    new_announcement_titles: list[str],
    is_initial_sync: bool = False,
) -> None:
    """Called after Moodle sync: optionally auto-scan announcements and send batched Discord alerts."""
    if is_initial_sync:
        return

    settings = get_or_default_notification_settings(db)

    # 1. Auto-scan newly arrived announcements for dates (1 batched call only if new announcements exist)
    dates_found = 0
    if new_announcement_titles and settings.auto_scan_announcements:
        try:
            res = scan_announcements_for_deadlines(db)
            dates_found = res.deadlines_found
        except Exception as exc:
            logger.warning("Auto-scan announcements after sync failed: %s", exc)

    if not settings.discord_webhook_url:
        return

    stamp = utcnow().strftime("%Y%m%d%H%M")

    # 2. Alert on newly posted assignments
    if new_assignment_titles and settings.notify_new_assignments:
        lines = [f"• {t}" for t in new_assignment_titles[:8]]
        send_deduplicated_alert(
            db=db,
            settings=settings,
            event_key=f"sync:assign:{stamp}:{len(new_assignment_titles)}",
            title=f"New Assignment Posted ({len(new_assignment_titles)})",
            description="\n".join(lines),
            color=COLOR_AMBER,
        )

    # 3. Alert on new announcements (plus any proposed dates sent to Confirmation Inbox)
    if new_announcement_titles and settings.notify_new_announcements:
        lines = [f"• {t}" for t in new_announcement_titles[:8]]
        if dates_found > 0:
            lines.append(f"\n**{dates_found} date(s)** detected and queued in your Confirmation Inbox.")
        send_deduplicated_alert(
            db=db,
            settings=settings,
            event_key=f"sync:ann:{stamp}:{len(new_announcement_titles)}",
            title=f"New Course Announcement ({len(new_announcement_titles)})",
            description="\n".join(lines),
            color=COLOR_CHARCOAL,
        )
