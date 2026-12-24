from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.storage import LocalFileStorage
from app.domains.ai.extractor import extract_document
from app.domains.ingestion.moodle_rest import MoodleRestConnector
from app.models import Course, Deadline, Material, MaterialInsight, utcnow

DocTypeLiteral = Literal[
    "syllabus",
    "lecture",
    "tutorial",
    "assignment",
    "exam_info",
    "textbook",
    "admin",
    "other",
]


class ExtractedDeadlineSchema(BaseModel):
    title: str = Field(description="Concise assignment, quiz, midterm, or exam title.")
    due_at_iso: str = Field(
        description="ISO-8601 date or datetime string (e.g. 2026-10-15T23:59:00-04:00 or 2026-10-15). "
        "ONLY include if an explicit calendar date is stated in the document."
    )
    description: str | None = Field(
        default=None, description="Short requirement or weighting note (e.g. 'Worth 15%, chapters 1-4')."
    )
    source_citation: str = Field(
        description="Exact page or slide reference in the document, e.g. 'Page 3' or 'Slide 12'."
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence from 0.0 to 1.0 that this date is an actual deadline/exam date.",
    )


class MaterialAnalysisResult(BaseModel):
    doc_type: DocTypeLiteral = Field(description="Classified academic document type.")
    summary_markdown: str = Field(
        description="Clean, structured study summary in Markdown with explicit [Page X] or [Slide X] citations."
    )
    key_topics: list[str] = Field(
        default_factory=list,
        description="3 to 8 concise topic labels covered in this document.",
    )
    extracted_deadlines: list[ExtractedDeadlineSchema] = Field(
        default_factory=list,
        description="Explicitly stated assignment due dates, quiz dates, midterms, or final exams. "
        "Leave empty if no concrete calendar dates are present. NEVER invent dates.",
    )


def _build_prompt(course: Course, material: Material, text_excerpt: str, truncated: bool) -> str:
    mode_guidance = {
        "math": (
            "This is a math/problem-solving course. Emphasize formal definitions, key formulas/theorems "
            "(using clean Markdown/LaTeX like `$E[X]$`), conditions for applying each method, and problem-solving steps."
        ),
        "theory": (
            "This is a theory/concept-heavy course. Emphasize core concepts, definitions, architectures, "
            "comparisons/trade-offs, and exam-relevant distinctions."
        ),
        "balanced": (
            "Balance conceptual explanations with concrete formulas, algorithms, code patterns, or worked examples."
        ),
    }.get(course.study_mode, "")

    is_likely_syllabus = any(k in material.filename.lower() for k in ("outline", "syllabus"))
    syllabus_instructions = (
        """2. THIS IS A COURSE OUTLINE / SYLLABUS — produce a **comprehensive, detailed** `summary_markdown` (do NOT over-condense it). Include every one of these sections if present in the document, with exact `[Page X]` citations:
   - **Instructor & Staff**: Full professor name(s), email address(es), office location, office hours, TA/lab instructor names & emails.
   - **Schedule & Logistics**: Lecture/tutorial/lab times, rooms, prerequisites, and communication rules.
   - **Required & Recommended Textbooks / Tools**: Exact book titles, authors, editions, software/platforms (e.g. Gradescope, WebWork, GitHub).
   - **Grading Breakdown**: Complete Markdown table of every assessment component and its exact percentage weight.
   - **Passing Conditions & Academic Policies**: Minimum exam/final passing rules (e.g. 50% rule), late submission penalties, missed exam / deferral rules, collaboration/AI policies.
   - **Weekly Topic & Evaluation Schedule**: Complete chronological outline of topics and assessment milestones."""
        if is_likely_syllabus
        else """2. Write a crisp, scannable `summary_markdown` using short sections and bullet points. Cite exact `[Page X]` or `[Slide X]` references throughout.
   - If `doc_type` is `syllabus`, extract FULL details: Instructor name(s), email(s), office hours, TA(s), required textbooks, complete Grading Breakdown table, passing rules/policies, and weekly topic schedule.
   - If `doc_type` is `assignment`, include Deliverables, Constraints, and Submission Requirements.
   - If `doc_type` is `textbook`, give a high-level chapter overview without over-summarizing every page."""
    )

    return f"""You are Lectio, a precise academic assistant for a Concordia University student.
Analyze the following course material and return structured JSON matching the schema.

Course: {course.fullname} ({course.shortname})
Term: {course.term or "Unknown"}
Section: {material.section_name or "General"}
Filename: {material.filename}
Study Mode Guidance: {mode_guidance}

Strict accuracy rules:
1. Classify `doc_type` accurately (`syllabus`, `lecture`, `tutorial`, `assignment`, `exam_info`, `textbook`, `admin`, `other`).
{syllabus_instructions}
3. Extract `extracted_deadlines` ONLY when an explicit calendar date is stated in the document.
   - NEVER guess or invent a date (e.g., ignore vague phrases like "Week 5" unless an actual calendar date is given).
   - If only a date (no time) is given, use `YYYY-MM-DD` (we will default to 23:59 local time).
   - Include exact `source_citation` (e.g., `Page 2`).
{"Note: The extracted text below was truncated due to length." if truncated else ""}

--- DOCUMENT CONTENT ---
{text_excerpt}
"""


def parse_iso_deadline(raw: str) -> datetime | None:
    val = (raw or "").strip()
    if not val:
        return None
    # Handle YYYY-MM-DD date-only strings cleanly
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", val):
        try:
            dt = datetime.fromisoformat(val)
            return dt.replace(hour=23, minute=59, tzinfo=timezone.utc)
        except ValueError:
            return None
    try:
        dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "item"


FALLBACK_FLASH_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
]


def _is_transient_overload(exc: Exception) -> bool:
    msg = str(exc).upper()
    return "503" in msg or "UNAVAILABLE" in msg or "OVERLOADED" in msg or "500" in msg


def run_gemini_analysis(
    course: Course,
    material: Material,
    file_path: Path,
    api_key: str,
    model_name: str,
) -> tuple[MaterialAnalysisResult, str]:
    extracted = extract_document(file_path, material.mime_type)
    prompt = _build_prompt(course, material, extracted.text, extracted.truncated)

    client = genai.Client(api_key=api_key)
    contents: list = [prompt]
    if extracted.needs_multimodal_pdf and file_path.suffix.lower() == ".pdf":
        contents.append(
            types.Part.from_bytes(
                data=file_path.read_bytes(),
                mime_type="application/pdf",
            )
        )

    candidate_models = list(dict.fromkeys([model_name, *FALLBACK_FLASH_MODELS]))
    last_exc: Exception | None = None

    for candidate in candidate_models:
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=candidate,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=MaterialAnalysisResult,
                        temperature=0.2,
                    ),
                )
                if response.parsed is not None and isinstance(response.parsed, MaterialAnalysisResult):
                    return response.parsed, candidate
                return MaterialAnalysisResult.model_validate_json(response.text or "{}"), candidate
            except Exception as exc:
                last_exc = exc
                if _is_transient_overload(exc):
                    if attempt == 0:
                        time.sleep(1.5)
                        continue
                    # Move on to next fallback Flash model
                    break
                # Non-transient error (e.g. 404 model not available, 400, 429)
                if "404" in str(exc) or "NOT_FOUND" in str(exc).upper():
                    break
                raise

    if last_exc is not None:
        raise last_exc
    raise RuntimeError("Gemini analysis failed with no available model")


def analyze_material(
    db: Session,
    material: Material,
    force: bool = False,
) -> tuple[MaterialInsight, bool]:
    """Ensure material is cached locally, run Gemini analysis if needed, and queue extracted deadlines.

    Returns (insight, was_cached).
    """
    settings = get_settings()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured in .env")

    storage = LocalFileStorage(settings.file_storage_dir)
    course = material.course or db.get(Course, material.course_id)
    if course is None:
        raise RuntimeError("Associated course not found")

    # 1. Ensure file exists locally and has SHA-256
    if not material.storage_key or not storage.get_path(material.storage_key).exists():
        if not material.source_url:
            raise RuntimeError("Material has no local file and no Moodle source URL")
        connector = MoodleRestConnector(
            base_url=settings.moodle_base_url,
            token=settings.resolved_moodle_token,
            storage=storage,
        )
        raw_bytes = connector.download_material_bytes(material.source_url)
        key = storage.safe_key(course.shortname, material.filename)
        saved_key, sha256 = storage.save_bytes(key, raw_bytes)
        material.storage_key = saved_key
        material.content_sha256 = sha256
        material.file_size = len(raw_bytes)
        db.flush()

    file_path = storage.get_path(material.storage_key)

    # 2. Check SHA-256 cache before calling Gemini
    existing = db.scalar(select(MaterialInsight).where(MaterialInsight.material_id == material.id))
    if (
        not force
        and existing is not None
        and existing.content_sha256
        and existing.content_sha256 == material.content_sha256
    ):
        return existing, True

    # 3. Call Gemini structured analyzer (with automatic retry & Flash fallback)
    result, used_model = run_gemini_analysis(
        course=course,
        material=material,
        file_path=file_path,
        api_key=settings.gemini_api_key,
        model_name=settings.gemini_model,
    )

    # 4. Update material classification & upsert insight
    material.doc_type = result.doc_type

    queued_count = 0
    for item in result.extracted_deadlines:
        due_at = parse_iso_deadline(item.due_at_iso)
        if due_at is None:
            continue
        uid = f"ai-mat-{material.id}-{_slugify(item.title)}-{due_at.strftime('%Y%m%d')}"
        existing_dl = db.scalar(select(Deadline).where(Deadline.external_uid == uid))
        citation = f"{material.filename} · {item.source_citation}"
        if existing_dl is None:
            db.add(
                Deadline(
                    course_id=course.id,
                    external_uid=uid,
                    title=item.title.strip()[:255],
                    description=item.description,
                    due_at=due_at,
                    source_type="ai_extracted",
                    source_url=material.source_url,
                    source_citation=citation[:255],
                    confidence=round(float(item.confidence), 2),
                    status="pending_confirmation",
                    is_muted=False,
                )
            )
            queued_count += 1
        elif existing_dl.status == "pending_confirmation":
            existing_dl.due_at = due_at
            existing_dl.description = item.description or existing_dl.description
            existing_dl.source_citation = citation[:255]
            existing_dl.confidence = round(float(item.confidence), 2)

    topics_json = json.dumps(result.key_topics[:8])
    if existing is None:
        existing = MaterialInsight(
            material_id=material.id,
            content_sha256=material.content_sha256,
            doc_type_classified=result.doc_type,
            summary_markdown=result.summary_markdown,
            key_topics_json=topics_json,
            extracted_deadlines_count=queued_count,
            model_name=used_model,
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.add(existing)
    else:
        existing.content_sha256 = material.content_sha256
        existing.doc_type_classified = result.doc_type
        existing.summary_markdown = result.summary_markdown
        existing.key_topics_json = topics_json
        existing.extracted_deadlines_count = queued_count
        existing.model_name = used_model
        existing.updated_at = utcnow()

    db.commit()
    db.refresh(existing)
    return existing, False
