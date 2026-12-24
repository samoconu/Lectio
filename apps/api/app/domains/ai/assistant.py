from __future__ import annotations

import json
from datetime import datetime, timezone

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.domains.ai.study_generators import _call_gemini_structured
from app.models import (
    Announcement,
    AssistantMessage,
    Course,
    Deadline,
    Material,
    MaterialInsight,
    StudentProfile,
    utcnow,
)

MAX_CONTEXT_CHARS = 55_000


class AssistantQAResult(BaseModel):
    answer_markdown: str = Field(
        description="Clear, accurate answer in Markdown + KaTeX ($...$ / $$...$$), citing exact sources."
    )
    citations: list[str] = Field(
        default_factory=list,
        description="List of specific source references used (e.g. 'COMP348_Outline_Fall_2026.pdf · Page 2').",
    )


class EmailDraftPayload(BaseModel):
    to_hint: str = Field(description="Recipient role or email if known (e.g. 'Academic Advisor' or professor name).")
    subject: str = Field(description="Concise, professional email subject line including course code if relevant.")
    body: str = Field(description="Polite, concise email body ready for student review before sending.")


class AssistantEmailResult(BaseModel):
    notes_markdown: str = Field(
        description="Brief 1-2 sentence note highlighting any placeholder (like student ID) the student should check before sending."
    )
    draft: EmailDraftPayload
    citations: list[str] = Field(default_factory=list)


def _build_academic_context(db: Session, course_id: int | None) -> str:
    sections: list[str] = []
    now = datetime.now(timezone.utc)
    sections.append(f"Current UTC date/time: {now.strftime('%Y-%m-%d %H:%M UTC')}")

    # 0. Student Profile (personal details for emails & personalization)
    profile = db.scalar(select(StudentProfile).limit(1))
    if profile:
        p_lines = []
        if profile.full_name:
            p_lines.append(f"- Name: {profile.full_name}")
        if profile.student_id:
            p_lines.append(f"- Student ID: {profile.student_id}")
        if profile.concordia_email:
            p_lines.append(f"- Concordia Email: {profile.concordia_email}")
        if profile.program:
            p_lines.append(f"- Program: {profile.program}")
        if profile.advisor_name or profile.advisor_email:
            p_lines.append(
                f"- Academic Advisor: {profile.advisor_name or 'N/A'} ({profile.advisor_email or 'email not set'})"
            )
        if p_lines:
            sections.append("## Student Profile\n" + "\n".join(p_lines))

    # 1. Courses
    course_stmt = select(Course).order_by(Course.shortname.asc())
    if course_id is not None:
        course_stmt = course_stmt.where(Course.id == course_id)
    else:
        course_stmt = course_stmt.where(Course.is_active.is_(True))
    courses = list(db.scalars(course_stmt))
    course_ids = [c.id for c in courses]

    if courses:
        lines = [f"- {c.shortname}: {c.fullname} (term={c.term or 'N/A'}, study_mode={c.study_mode})" for c in courses]
        sections.append("## Enrolled Courses\n" + "\n".join(lines))

    # 2. Deadlines
    dl_stmt = (
        select(Deadline)
        .options(selectinload(Deadline.course))
        .where(Deadline.is_muted.is_(False), Deadline.status.in_(["confirmed", "pending_confirmation"]))
        .order_by(Deadline.due_at.asc())
        .limit(25)
    )
    if course_id is not None:
        dl_stmt = dl_stmt.where(Deadline.course_id == course_id)
    deadlines = list(db.scalars(dl_stmt))
    if deadlines:
        lines = []
        for d in deadlines:
            code = d.course.shortname if d.course else "General"
            cite = f" [{d.source_citation}]" if d.source_citation else ""
            lines.append(
                f"- [{code}] {d.title} | due={d.due_at.strftime('%Y-%m-%d %H:%M UTC')} | status={d.status}{cite}"
            )
        sections.append("## Deadlines\n" + "\n".join(lines))

    # 3. Recent Announcements
    ann_stmt = (
        select(Announcement)
        .options(selectinload(Announcement.course))
        .order_by(Announcement.posted_at.desc())
        .limit(12)
    )
    if course_id is not None:
        ann_stmt = ann_stmt.where(Announcement.course_id == course_id)
    elif course_ids:
        ann_stmt = ann_stmt.where(Announcement.course_id.in_(course_ids))
    announcements = list(db.scalars(ann_stmt))
    if announcements:
        lines = []
        for a in announcements:
            code = a.course.shortname if a.course else "Course"
            author = f" by {a.author}" if a.author else ""
            snippet = a.body_text[:450]
            lines.append(f"- [{code}] {a.title} ({a.posted_at.strftime('%Y-%m-%d')}{author}): {snippet}")
        sections.append("## Recent Moodle Announcements\n" + "\n".join(lines))

    # 4. Analyzed Material Insights (grounded course knowledge)
    ins_stmt = (
        select(MaterialInsight)
        .join(Material, Material.id == MaterialInsight.material_id)
        .options(selectinload(MaterialInsight.material).selectinload(Material.course))
        .order_by(MaterialInsight.updated_at.desc())
        .limit(15)
    )
    if course_id is not None:
        ins_stmt = ins_stmt.where(Material.course_id == course_id)
    elif course_ids:
        ins_stmt = ins_stmt.where(Material.course_id.in_(course_ids))
    insights = list(db.scalars(ins_stmt))
    if insights:
        blocks = []
        for ins in insights:
            mat = ins.material
            code = mat.course.shortname if mat and mat.course else "Course"
            fname = mat.filename if mat else f"Material {ins.material_id}"
            blocks.append(f"### [{code}] {fname} ({ins.doc_type_classified})\n{ins.summary_markdown}")
        sections.append("## Analyzed Course Materials\n" + "\n\n".join(blocks))

    # 5. Recent conversation history in this scope
    hist_stmt = select(AssistantMessage).order_by(AssistantMessage.created_at.desc()).limit(6)
    if course_id is not None:
        hist_stmt = hist_stmt.where(AssistantMessage.course_id == course_id)
    else:
        hist_stmt = hist_stmt.where(AssistantMessage.course_id.is_(None))
    history = list(reversed(list(db.scalars(hist_stmt))))
    if history:
        lines = [f"{m.role.upper()}: {m.content_markdown[:500]}" for m in history]
        sections.append("## Recent Conversation\n" + "\n".join(lines))

    return "\n\n".join(sections)[:MAX_CONTEXT_CHARS]


def ask_lectio(
    db: Session,
    message: str,
    course_id: int | None = None,
    mode: str = "qa",
) -> AssistantMessage:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured in .env")

    clean_mode = "email_draft" if mode == "email_draft" else "qa"
    context = _build_academic_context(db, course_id)

    # Persist user message first
    user_msg = AssistantMessage(
        course_id=course_id,
        role="user",
        mode=clean_mode,
        content_markdown=message.strip(),
        created_at=utcnow(),
    )
    db.add(user_msg)
    db.flush()

    if clean_mode == "email_draft":
        prompt = f"""You are Lectio, a Concordia University personal academic assistant drafting an email on the student's behalf.
Use the student's real profile details (Name, Student ID, Program, Advisor) and course codes, professor names/emails, and dates from the context below.
Rules:
1. Keep the email concise, respectful, and ready to send from a `@live.concordia.ca` student inbox.
2. Use the student's actual Name and Student ID from `Student Profile` if present; only use `[Student ID]` if not yet saved in the profile.
3. Never invent dates, policies, or email addresses.
4. Return structured JSON with `notes_markdown`, `draft` (`to_hint`, `subject`, `body`), and `citations`.

--- ACADEMIC CONTEXT ---
{context}

--- STUDENT REQUEST ---
{message.strip()}"""
        result, used_model = _call_gemini_structured(
            contents=[prompt],
            schema=AssistantEmailResult,
            api_key=settings.gemini_api_key,
            primary_model=settings.gemini_model,
            temperature=0.25,
        )
        reply = AssistantMessage(
            course_id=course_id,
            role="assistant",
            mode="email_draft",
            content_markdown=result.notes_markdown,
            email_draft_json=json.dumps(result.draft.model_dump()),
            citations_json=json.dumps(result.citations[:10]),
            model_name=used_model,
            created_at=utcnow(),
        )
    else:
        prompt = f"""You are Lectio, a precise personal academic assistant for a Concordia University student.
Answer the student's question grounded strictly in the academic context below (their synced courses, deadlines, announcements, and analyzed course materials).
Rules:
1. Cite exact source filenames and page/slide numbers when answering from course materials.
2. Use clean Markdown and KaTeX (`$...$` / `$$...$$`) for equations.
3. NEVER invent deadlines, exam dates, or course policies. If a file hasn't been analyzed yet or the answer is not in the context, state that clearly and suggest analyzing the relevant PDF/outline.
4. Keep answers direct, well-structured, and high-signal.

--- ACADEMIC CONTEXT ---
{context}

--- STUDENT QUESTION ---
{message.strip()}"""
        result, used_model = _call_gemini_structured(
            contents=[prompt],
            schema=AssistantQAResult,
            api_key=settings.gemini_api_key,
            primary_model=settings.gemini_model,
            temperature=0.2,
        )
        reply = AssistantMessage(
            course_id=course_id,
            role="assistant",
            mode="qa",
            content_markdown=result.answer_markdown,
            citations_json=json.dumps(result.citations[:10]),
            model_name=used_model,
            created_at=utcnow(),
        )

    db.add(reply)
    db.commit()
    db.refresh(reply)
    return reply
