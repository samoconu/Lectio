from __future__ import annotations

import re
from dataclasses import dataclass

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.domains.ai.analyzer import parse_iso_deadline
from app.domains.ai.study_generators import _call_gemini_structured
from app.models import Announcement, Deadline, utcnow

MAX_ANNOUNCEMENTS_PER_BATCH = 15


class AnnouncementDeadlineItem(BaseModel):
    announcement_id: int = Field(description="The exact integer ID of the announcement this date came from.")
    title: str = Field(description="Concise event/deadline title (e.g. 'Midterm Exam', 'Assignment 2 Extended').")
    due_at_iso: str = Field(
        description="Explicit ISO-8601 date or datetime (e.g. '2026-10-15T15:00:00-04:00' or '2026-10-15'). "
        "Include ONLY when an explicit calendar date is stated."
    )
    description: str | None = Field(
        default=None,
        description="Short note such as room number, coverage, or change details (e.g. 'Moved from Oct 10').",
    )
    confidence: float = Field(ge=0.0, le=1.0)


class AnnouncementDeadlineBatch(BaseModel):
    deadlines: list[AnnouncementDeadlineItem] = Field(default_factory=list)


@dataclass
class AnnouncementScanResult:
    scanned_count: int
    deadlines_found: int
    model_name: str | None


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "event"


def scan_announcements_for_deadlines(
    db: Session,
    course_id: int | None = None,
    force: bool = False,
) -> AnnouncementScanResult:
    """Batch-scan unscanned Moodle announcements in a single Gemini call and queue dates for confirmation."""
    settings = get_settings()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured in .env")

    stmt = (
        select(Announcement)
        .options(selectinload(Announcement.course))
        .order_by(Announcement.posted_at.desc())
        .limit(MAX_ANNOUNCEMENTS_PER_BATCH)
    )
    if course_id is not None:
        stmt = stmt.where(Announcement.course_id == course_id)
    if not force:
        stmt = stmt.where(Announcement.scanned_at.is_(None))

    announcements = list(db.scalars(stmt))
    if not announcements:
        return AnnouncementScanResult(scanned_count=0, deadlines_found=0, model_name=None)

    ann_by_id = {a.id: a for a in announcements}
    blocks: list[str] = []
    for a in announcements:
        course_label = a.course.fullname if a.course else f"Course {a.course_id}"
        posted = a.posted_at.strftime("%Y-%m-%d")
        blocks.append(
            f"[Announcement ID: {a.id}]\n"
            f"Course: {course_label}\n"
            f"Posted: {posted} | Author: {a.author or 'Instructor'}\n"
            f"Title: {a.title}\n"
            f"Body: {a.body_text[:1500]}"
        )

    prompt = f"""You are Lectio, scanning Concordia University Moodle announcements for explicit academic dates (midterms, final exams, quizzes, assignment due dates, extensions, or rescheduled dates).

Strict accuracy rules:
1. Extract a deadline ONLY if the announcement states a concrete calendar date (e.g. "October 15 at 3pm", "Nov 3", "2026-10-20").
2. If the month and day are stated without a year, use the year from the announcement's Posted date / Course term.
3. NEVER invent dates or guess vague phrases like "next Friday", "in two weeks", or "soon".
4. Always return the exact `announcement_id` from the `[Announcement ID: N]` header.
5. If an announcement is general chatter with no explicit academic date, emit nothing for it.

--- ANNOUNCEMENTS ---
{"\n\n".join(blocks)}"""

    batch, used_model = _call_gemini_structured(
        contents=[prompt],
        schema=AnnouncementDeadlineBatch,
        api_key=settings.gemini_api_key,
        primary_model=settings.gemini_model,
        temperature=0.1,
    )

    found = 0
    for item in batch.deadlines:
        ann = ann_by_id.get(item.announcement_id)
        if ann is None:
            continue
        due_at = parse_iso_deadline(item.due_at_iso)
        if due_at is None:
            continue

        uid = f"ai-ann-{ann.id}-{_slugify(item.title)}-{due_at.strftime('%Y%m%d')}"
        existing = db.scalar(select(Deadline).where(Deadline.external_uid == uid))
        citation = f"Announcement: {ann.title[:100]}"
        if existing is None:
            db.add(
                Deadline(
                    course_id=ann.course_id,
                    external_uid=uid,
                    title=item.title.strip()[:255],
                    description=item.description,
                    due_at=due_at,
                    source_type="announcement_ai",
                    source_url=ann.source_url,
                    source_citation=citation[:255],
                    confidence=round(float(item.confidence), 2),
                    status="pending_confirmation",
                    is_muted=False,
                )
            )
            found += 1
        elif existing.status == "pending_confirmation":
            existing.due_at = due_at
            existing.description = item.description or existing.description
            existing.confidence = round(float(item.confidence), 2)

    now = utcnow()
    for a in announcements:
        a.scanned_at = now

    db.commit()
    return AnnouncementScanResult(
        scanned_count=len(announcements),
        deadlines_found=found,
        model_name=used_model,
    )
