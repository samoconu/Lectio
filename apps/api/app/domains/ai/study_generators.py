from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Literal, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.storage import LocalFileStorage
from app.domains.ai.analyzer import FALLBACK_FLASH_MODELS, _is_transient_overload
from app.domains.ai.extractor import extract_document
from app.domains.ingestion.moodle_rest import MoodleRestConnector
from app.models import Course, CourseFormulaSheet, Flashcard, Material, MaterialInsight, PracticeSheet, utcnow

T = TypeVar("T", bound=BaseModel)


class FlashcardItemSchema(BaseModel):
    front_markdown: str = Field(description="Clear, concise question or prompt (supports LaTeX $...$).")
    back_markdown: str = Field(description="Accurate, direct answer grounded strictly in the source material.")
    source_citation: str = Field(description="Exact page or slide reference, e.g. 'Page 4' or 'Slide 9'.")


class FlashcardBatchSchema(BaseModel):
    cards: list[FlashcardItemSchema] = Field(default_factory=list)


class PracticeProblemSchema(BaseModel):
    prompt_markdown: str = Field(description="Self-contained problem statement using LaTeX ($...$ / $$...$$) where needed.")
    difficulty: Literal["foundation", "standard", "exam"] = Field(description="Problem difficulty tier.")
    hint_1: str = Field(description="First subtle nudge (e.g. which law/theorem/distribution applies).")
    hint_2: str = Field(description="Second concrete setup hint (equations or intermediate step).")
    solution_markdown: str = Field(description="Complete, clear step-by-step worked solution with final answer.")
    source_citation: str = Field(description="Exact page/slide reference this problem is grounded in.")


class PracticeSheetSchema(BaseModel):
    title: str = Field(description="Short descriptive title for this practice sheet.")
    problems: list[PracticeProblemSchema] = Field(default_factory=list)


class FormulaSheetSchema(BaseModel):
    content_markdown: str = Field(
        description="Well-organized course-wide Formula, Theorem & Conditions Cheat Sheet in Markdown + KaTeX."
    )


class AssignmentPromptSchema(BaseModel):
    prompt_text: str = Field(
        description="A complete, copy-ready prompt for a frontier reasoning model to produce a step-by-step "
        "reference solution, explanation, and verification test cases for self-checking."
    )


def _call_gemini_structured(
    contents: list,
    schema: type[T],
    api_key: str,
    primary_model: str,
    temperature: float = 0.3,
) -> tuple[T, str]:
    client = genai.Client(api_key=api_key)
    candidate_models = list(dict.fromkeys([primary_model, *FALLBACK_FLASH_MODELS]))
    last_exc: Exception | None = None

    for candidate in candidate_models:
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=candidate,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=schema,
                        temperature=temperature,
                    ),
                )
                if response.parsed is not None and isinstance(response.parsed, schema):
                    return response.parsed, candidate
                return schema.model_validate_json(response.text or "{}"), candidate
            except Exception as exc:
                last_exc = exc
                if _is_transient_overload(exc):
                    if attempt == 0:
                        time.sleep(1.5)
                        continue
                    break
                if "404" in str(exc) or "NOT_FOUND" in str(exc).upper():
                    break
                raise

    if last_exc is not None:
        raise last_exc
    raise RuntimeError("Gemini generation failed with no available model")


def _ensure_local_material_file(db: Session, material: Material, course: Course) -> Path:
    settings = get_settings()
    storage = LocalFileStorage(settings.file_storage_dir)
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
    return storage.get_path(material.storage_key)


def _build_material_contents(prompt: str, file_path: Path, mime_type: str | None) -> list:
    extracted = extract_document(file_path, mime_type)
    full_prompt = f"{prompt}\n\n--- DOCUMENT CONTENT ---\n{extracted.text}"
    contents: list = [full_prompt]
    if extracted.needs_multimodal_pdf and file_path.suffix.lower() == ".pdf":
        contents.append(types.Part.from_bytes(data=file_path.read_bytes(), mime_type="application/pdf"))
    return contents


def generate_flashcards_for_material(
    db: Session,
    material: Material,
    count: int = 8,
) -> list[Flashcard]:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured in .env")

    course = material.course or db.get(Course, material.course_id)
    if course is None:
        raise RuntimeError("Associated course not found")

    file_path = _ensure_local_material_file(db, material, course)
    prompt = f"""You are Lectio, creating high-signal spaced-repetition flashcards for a Concordia University student.
Course: {course.fullname} ({course.shortname}) | Study Mode: {course.study_mode}
File: {material.filename}

Generate up to {count} atomic, exam-useful flashcards grounded STRICTLY in the document below.
Rules:
1. One crisp concept, definition, trade-off, or formula condition per card (never walls of text).
2. Use valid LaTeX (`$...$`) for mathematical notation.
3. Always cite the exact page or slide (`Page X` or `Slide X`).
4. Never invent facts not present in the document."""

    contents = _build_material_contents(prompt, file_path, material.mime_type)
    batch, _model = _call_gemini_structured(
        contents=contents,
        schema=FlashcardBatchSchema,
        api_key=settings.gemini_api_key,
        primary_model=settings.gemini_model,
    )

    created: list[Flashcard] = []
    for item in batch.cards:
        fc = Flashcard(
            course_id=course.id,
            material_id=material.id,
            front_markdown=item.front_markdown.strip(),
            back_markdown=item.back_markdown.strip(),
            source_citation=f"{material.filename} · {item.source_citation}"[:255],
            due_at=utcnow(),
        )
        db.add(fc)
        created.append(fc)

    db.commit()
    for fc in created:
        db.refresh(fc)
    return created


def generate_practice_sheet_for_material(
    db: Session,
    material: Material,
    count: int = 5,
) -> PracticeSheet:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured in .env")

    course = material.course or db.get(Course, material.course_id)
    if course is None:
        raise RuntimeError("Associated course not found")

    file_path = _ensure_local_material_file(db, material, course)
    prompt = f"""You are Lectio, creating a focused Practice Problem Sheet for a Concordia University student.
Course: {course.fullname} ({course.shortname}) | Study Mode: {course.study_mode}
File: {material.filename}

Generate {count} progressively challenging practice problems grounded STRICTLY in the notation, methods, and topics of this document:
- Mix `foundation`, `standard`, and `exam` difficulty.
- For math/engineering/stats courses, include concrete numerical or derivation problems using clean LaTeX (`$...$` and `$$...$$`) and carefully double-check every arithmetic step in `solution_markdown`.
- For CS/software courses, include tracing, design, complexity, or short coding/debugging problems.
- Provide two progressive hints (`hint_1` subtle nudge, `hint_2` concrete setup) so the student can solve without spoiling the answer."""

    contents = _build_material_contents(prompt, file_path, material.mime_type)
    sheet_data, used_model = _call_gemini_structured(
        contents=contents,
        schema=PracticeSheetSchema,
        api_key=settings.gemini_api_key,
        primary_model=settings.gemini_model,
        temperature=0.25,
    )

    sheet = PracticeSheet(
        course_id=course.id,
        material_id=material.id,
        title=sheet_data.title.strip()[:255] or f"Practice Sheet · {material.filename}",
        problems_json=json.dumps([p.model_dump() for p in sheet_data.problems]),
        model_name=used_model,
        created_at=utcnow(),
    )
    db.add(sheet)
    db.commit()
    db.refresh(sheet)
    return sheet


def generate_course_formula_sheet(db: Session, course: Course) -> CourseFormulaSheet:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured in .env")

    insights = list(
        db.scalars(
            select(MaterialInsight)
            .join(Material, Material.id == MaterialInsight.material_id)
            .where(Material.course_id == course.id)
            .order_by(MaterialInsight.updated_at.asc())
        )
    )
    if not insights:
        raise RuntimeError(
            "Analyze at least one lecture or course file first before compiling the Course Formula Sheet."
        )

    compiled_blocks: list[str] = []
    for ins in insights:
        mat = db.get(Material, ins.material_id)
        name = mat.filename if mat else f"Material {ins.material_id}"
        compiled_blocks.append(f"### Source: {name} ({ins.doc_type_classified})\n{ins.summary_markdown}")

    joined = "\n\n".join(compiled_blocks)[:80_000]
    prompt = f"""You are Lectio, compiling a master Course Formula, Theorem & Conditions Cheat Sheet for exam prep.
Course: {course.fullname} ({course.shortname}) | Study Mode: {course.study_mode}

Synthesize all analyzed materials below into one crisp, exam-ready reference sheet in Markdown + KaTeX (`$...$` and `$$...$$`):
1. Group logically by topic/chapter.
2. For each formula, theorem, law, or algorithm: state the equation/rule, define variables/units, and clearly state **when to use it / conditions**.
3. Retain source filenames in parentheses where helpful.
4. Keep it dense, clean, and scannable—no fluff or introductory filler.

--- ANALYZED COURSE SUMMARIES ---
{joined}"""

    result, used_model = _call_gemini_structured(
        contents=[prompt],
        schema=FormulaSheetSchema,
        api_key=settings.gemini_api_key,
        primary_model=settings.gemini_model,
        temperature=0.15,
    )

    existing = db.scalar(select(CourseFormulaSheet).where(CourseFormulaSheet.course_id == course.id))
    if existing is None:
        existing = CourseFormulaSheet(
            course_id=course.id,
            content_markdown=result.content_markdown,
            source_materials_count=len(insights),
            model_name=used_model,
            updated_at=utcnow(),
        )
        db.add(existing)
    else:
        existing.content_markdown = result.content_markdown
        existing.source_materials_count = len(insights)
        existing.model_name = used_model
        existing.updated_at = utcnow()

    db.commit()
    db.refresh(existing)
    return existing


def generate_assignment_prompt_for_material(
    db: Session,
    material: Material,
    force: bool = False,
) -> tuple[str, str, bool]:
    """Generate (or return cached) copy-ready reference study prompt for an assignment spec."""
    settings = get_settings()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured in .env")

    course = material.course or db.get(Course, material.course_id)
    if course is None:
        raise RuntimeError("Associated course not found")

    existing = db.scalar(select(MaterialInsight).where(MaterialInsight.material_id == material.id))
    if not force and existing is not None and existing.assignment_prompt:
        return existing.assignment_prompt, existing.model_name, True

    file_path = _ensure_local_material_file(db, material, course)
    prompt = f"""You are Lectio, helping a Concordia University student prepare a clear, structured prompt to paste into a frontier reasoning model so they can generate a step-by-step reference solution to compare against their own independent attempt.

Course: {course.fullname} ({course.shortname}) | Study Mode: {course.study_mode}
Assignment File: {material.filename}

Read the assignment specification below and write ONE self-contained, copy-ready prompt (`prompt_text`) that:
1. States the course context, required programming language/tools/notation, and every deliverable & constraint verbatim from the spec.
2. Lists all specific questions, parts, edge cases, and grading criteria mentioned in the document.
3. Instructs the reasoning model to:
   - Walk through the problem step-by-step using clean, idiomatic undergraduate-level methods appropriate for this course (no unnecessary over-engineering or exotic libraries not allowed by the spec).
   - Explain the reasoning behind each step and highlight common pitfalls.
   - Provide concrete verification test cases / sanity checks so the student can check their own solution against it.
4. Keep the prompt crisp, well-organized, and strictly faithful to the document (never invent requirements)."""

    contents = _build_material_contents(prompt, file_path, material.mime_type)
    result, used_model = _call_gemini_structured(
        contents=contents,
        schema=AssignmentPromptSchema,
        api_key=settings.gemini_api_key,
        primary_model=settings.gemini_model,
        temperature=0.2,
    )

    clean_prompt = result.prompt_text.strip()
    if existing is None:
        existing = MaterialInsight(
            material_id=material.id,
            content_sha256=material.content_sha256,
            doc_type_classified=material.doc_type or "assignment",
            summary_markdown="Assignment prompt generated. Click **Re-analyze** for a full document summary.",
            key_topics_json="[]",
            assignment_prompt=clean_prompt,
            extracted_deadlines_count=0,
            model_name=used_model,
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.add(existing)
    else:
        existing.assignment_prompt = clean_prompt
        existing.updated_at = utcnow()

    db.commit()
    return clean_prompt, used_model, False
