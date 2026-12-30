from __future__ import annotations

import json
from typing import Literal

from google.genai import types
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.domains.ai.study_generators import _call_gemini_structured
from app.models import ClassSession, utcnow


class ParsedSessionSchema(BaseModel):
    course_code: str = Field(description="Normalized course code, e.g. 'COMP 353' or 'EDUC 240'.")
    course_title: str | None = Field(default=None, description="Optional course title if visible.")
    section: str | None = Field(default=None, description="Section code, e.g. 'Y', 'G-X', 'N NC', 'EC'.")
    component: Literal["Lecture", "Tutorial", "Lab", "Online"] = Field(description="Class component type.")
    day_of_week: int | None = Field(
        default=None,
        description="0=Monday, 1=Tuesday, 2=Wednesday, 3=Thursday, 4=Friday, 5=Saturday, 6=Sunday, or null if async Online.",
    )
    start_time: str | None = Field(default=None, description="24-hour HH:MM start time, e.g. '10:15' or '17:45'.")
    end_time: str | None = Field(default=None, description="24-hour HH:MM end time, e.g. '11:30' or '20:15'.")
    location: str | None = Field(default=None, description="Building/room if visible, otherwise null.")


class ParsedScheduleBatch(BaseModel):
    term: str = Field(description="Semester label, e.g. 'Winter 2027'.")
    start_date: str = Field(description="Term start date YYYY-MM-DD.")
    end_date: str = Field(description="Term end date YYYY-MM-DD.")
    sessions: list[ParsedSessionSchema] = Field(default_factory=list)


def import_schedule_from_image(
    db: Session,
    image_bytes: bytes,
    mime_type: str,
    default_term: str = "Winter 2027",
    default_start_date: str = "2027-01-11",
    default_end_date: str = "2027-04-12",
    excluded_dates: list[str] | None = None,
) -> list[ClassSession]:
    """Use Gemini multimodal vision to extract class blocks from a Student Centre schedule screenshot/PDF."""
    settings = get_settings()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured in .env")

    prompt = f"""Extract every weekly class, tutorial, lab, and online course block from this university schedule image/PDF.
Default term metadata (use unless explicitly shown otherwise in the image):
- Term: {default_term}
- Start date: {default_start_date}
- End date: {default_end_date}

Rules:
1. Convert all times to strict 24-hour `HH:MM` format (e.g. `1:15 PM` -> `13:15`, `9:30 PM` -> `21:30`).
2. `day_of_week`: 0=Monday, 1=Tuesday, 2=Wednesday, 3=Thursday, 4=Friday, 5=Saturday, 6=Sunday, or `null` for asynchronous Online courses.
3. Include every recurring occurrence separately (e.g. if a class meets Monday and Wednesday, emit two entries: day 0 and day 2).
4. Infer `component` (`Lecture`, `Tutorial`, `Lab`, `Online`) accurately from section codes/labels."""

    part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type or "image/png")
    parsed, _model = _call_gemini_structured(
        contents=[prompt, part],
        schema=ParsedScheduleBatch,
        api_key=settings.gemini_api_key,
        primary_model=settings.gemini_model,
        temperature=0.1,
    )

    ex_json = json.dumps(excluded_dates) if excluded_dates else None
    created: list[ClassSession] = []
    for item in parsed.sessions:
        row = ClassSession(
            course_code=item.course_code.strip().upper(),
            course_title=item.course_title,
            section=item.section,
            component=item.component,
            day_of_week=item.day_of_week,
            start_time=item.start_time,
            end_time=item.end_time,
            location=item.location,
            term=parsed.term or default_term,
            start_date=parsed.start_date or default_start_date,
            end_date=parsed.end_date or default_end_date,
            excluded_dates_json=ex_json,
            timezone="America/Toronto",
            created_at=utcnow(),
        )
        db.add(row)
        created.append(row)

    db.commit()
    for r in created:
        db.refresh(r)
    return created
