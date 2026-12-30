from __future__ import annotations

from datetime import datetime, timezone
import json

from fastapi import APIRouter, Cookie, Depends, File, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.auth import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    create_session_token,
    is_auth_enabled,
    require_auth,
    verify_password,
    verify_session_token,
)
from app.core.config import get_settings
from app.core.db import get_db
from app.core.storage import LocalFileStorage
from app.domains.ai.analyzer import analyze_material
from app.domains.ai.announcement_scanner import scan_announcements_for_deadlines
from app.domains.ai.assistant import ask_lectio
from app.domains.ai.study_generators import (
    generate_assignment_prompt_for_material,
    generate_course_formula_sheet,
    generate_flashcards_for_material,
    generate_practice_sheet_for_material,
)
from app.domains.deadlines.ical import build_ical_feed
from app.domains.ingestion.moodle_rest import MoodleRestConnector, infer_doc_type
from app.domains.notifications.service import (
    build_todays_focus,
    get_or_default_notification_settings,
    handle_post_sync_notifications,
    send_test_notification,
)
from app.domains.schedule.ical import build_classes_ical_feed
from app.domains.schedule.importer import import_schedule_from_image
from app.domains.study.fsrs_service import apply_fsrs_review
from app.models import (
    Announcement,
    AssistantMessage,
    ClassSession,
    Course,
    CourseFormulaSheet,
    Deadline,
    Flashcard,
    Material,
    MaterialInsight,
    NotificationLog,
    NotificationSettings,
    PracticeSheet,
    StudentProfile,
    SyncRun,
    utcnow,
)
from app.schemas import (
    AnnouncementOut,
    AnnouncementScanOut,
    AssignmentPromptOut,
    AssistantAskIn,
    AssistantMessageOut,
    CalendarSubscriptionOut,
    ClassSessionCreate,
    ClassSessionOut,
    ClassSessionPatch,
    CourseDetailOut,
    CourseFormulaSheetOut,
    CourseOut,
    CoursePatch,
    DashboardOut,
    DeadlineCreate,
    DeadlineOut,
    DeadlinePatch,
    EmailDraftOut,
    FlashcardOut,
    FlashcardReviewIn,
    FocusItemOut,
    MaterialInsightOut,
    MaterialOut,
    NotificationLogOut,
    NotificationSettingsIn,
    NotificationSettingsOut,
    PracticeProblemOut,
    PracticeSheetOut,
    StudentProfileIn,
    StudentProfileOut,
    SyncRunOut,
    TodaysFocusOut,
)

public_router = APIRouter(prefix="/api/v1", tags=["public"])
router = APIRouter(prefix="/api/v1", tags=["lectio"], dependencies=[Depends(require_auth)])


class LoginIn(BaseModel):
    password: str


def _course_to_out(db: Session, course: Course) -> CourseOut:
    mat_count = db.scalar(select(func.count(Material.id)).where(Material.course_id == course.id)) or 0
    ann_count = db.scalar(select(func.count(Announcement.id)).where(Announcement.course_id == course.id)) or 0
    dl_count = (
        db.scalar(
            select(func.count(Deadline.id)).where(
                Deadline.course_id == course.id,
                Deadline.is_muted.is_(False),
                Deadline.status == "confirmed",
            )
        )
        or 0
    )
    return CourseOut(
        id=course.id,
        moodle_id=course.moodle_id,
        shortname=course.shortname,
        fullname=course.fullname,
        term=course.term,
        study_mode=course.study_mode,
        is_active=course.is_active,
        muted_patterns=course.muted_patterns,
        material_count=mat_count,
        announcement_count=ann_count,
        deadline_count=dl_count,
    )


def _deadline_to_out(d: Deadline) -> DeadlineOut:
    return DeadlineOut(
        id=d.id,
        course_id=d.course_id,
        course_shortname=d.course.shortname if d.course else None,
        title=d.title,
        description=d.description,
        due_at=d.due_at,
        source_type=d.source_type,
        source_url=d.source_url,
        source_citation=d.source_citation,
        confidence=d.confidence,
        status=d.status,
        is_muted=d.is_muted,
    )


def _announcement_to_out(a: Announcement) -> AnnouncementOut:
    return AnnouncementOut(
        id=a.id,
        course_id=a.course_id,
        course_shortname=a.course.shortname if a.course else None,
        title=a.title,
        body_text=a.body_text,
        author=a.author,
        source_url=a.source_url,
        posted_at=a.posted_at,
        is_scanned=a.scanned_at is not None,
    )


def _material_to_out(m: Material) -> MaterialOut:
    is_stale = False
    if m.insight is not None:
        if m.content_sha256 and m.insight.content_sha256 and m.content_sha256 != m.insight.content_sha256:
            is_stale = True
        elif m.remote_modified_at and m.insight.updated_at:
            rm = m.remote_modified_at
            iu = m.insight.updated_at
            if rm.tzinfo is None:
                rm = rm.replace(tzinfo=timezone.utc)
            if iu.tzinfo is None:
                iu = iu.replace(tzinfo=timezone.utc)
            if rm > iu:
                is_stale = True

    return MaterialOut(
        id=m.id,
        course_id=m.course_id,
        course_shortname=m.course.shortname if m.course else None,
        moodle_module_id=m.moodle_module_id,
        section_name=m.section_name,
        title=m.title,
        filename=m.filename,
        mime_type=m.mime_type,
        file_size=m.file_size,
        source_url=m.source_url,
        storage_key=m.storage_key,
        content_sha256=m.content_sha256,
        doc_type=m.doc_type,
        has_insight=m.insight is not None,
        is_stale=is_stale,
        remote_modified_at=m.remote_modified_at,
        updated_at=m.updated_at,
    )


def _insight_to_out(insight: MaterialInsight, was_cached: bool = False) -> MaterialInsightOut:
    try:
        topics = json.loads(insight.key_topics_json or "[]")
        if not isinstance(topics, list):
            topics = []
    except Exception:
        topics = []
    return MaterialInsightOut(
        id=insight.id,
        material_id=insight.material_id,
        doc_type_classified=insight.doc_type_classified,
        summary_markdown=insight.summary_markdown,
        key_topics=[str(t) for t in topics],
        assignment_prompt=insight.assignment_prompt,
        extracted_deadlines_count=insight.extracted_deadlines_count,
        model_name=insight.model_name,
        was_cached=was_cached,
        updated_at=insight.updated_at,
    )


@public_router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@public_router.get("/auth/me")
def auth_me(lectio_session: str | None = Cookie(default=None)) -> dict[str, bool]:
    enabled = is_auth_enabled()
    authenticated = True if not enabled else verify_session_token(lectio_session)
    return {"auth_enabled": enabled, "authenticated": authenticated}


@public_router.post("/auth/login")
def login(payload: LoginIn, response: Response) -> dict[str, bool]:
    if not is_auth_enabled():
        return {"authenticated": True, "auth_enabled": False}
    if not verify_password(payload.password):
        raise HTTPException(status_code=401, detail="Invalid password")
    settings = get_settings()
    token = create_session_token()
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    return {"authenticated": True, "auth_enabled": True}


@public_router.post("/auth/logout")
def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(key=SESSION_COOKIE_NAME)
    return {"authenticated": False}


@public_router.get("/calendar/feed.ics")
def get_calendar_feed(
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    settings = get_settings()
    if settings.ical_feed_token.strip():
        if not token or token != settings.ical_feed_token.strip():
            raise HTTPException(status_code=401, detail="Valid calendar feed token required")
    deadlines = list(
        db.scalars(
            select(Deadline)
            .options(selectinload(Deadline.course))
            .where(Deadline.status == "confirmed", Deadline.is_muted.is_(False))
            .order_by(Deadline.due_at.asc())
        )
    )
    payload = build_ical_feed(deadlines)
    return Response(content=payload, media_type="text/calendar; charset=utf-8")


@public_router.get("/calendar/classes.ics")
def get_classes_calendar_feed(
    token: str | None = Query(default=None),
    term: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    settings = get_settings()
    if settings.ical_feed_token.strip():
        if not token or token != settings.ical_feed_token.strip():
            raise HTTPException(status_code=401, detail="Valid calendar feed token required")
    stmt = select(ClassSession).order_by(ClassSession.day_of_week.asc(), ClassSession.start_time.asc())
    if term:
        stmt = stmt.where(ClassSession.term == term)
    sessions = list(db.scalars(stmt))
    payload = build_classes_ical_feed(sessions)
    return Response(content=payload, media_type="text/calendar; charset=utf-8")


@router.get("/dashboard", response_model=DashboardOut)
def get_dashboard(db: Session = Depends(get_db)) -> DashboardOut:
    courses = list(db.scalars(select(Course).order_by(Course.is_active.desc(), Course.shortname.asc())))
    now = datetime.now(timezone.utc)

    upcoming = list(
        db.scalars(
            select(Deadline)
            .options(selectinload(Deadline.course))
            .where(
                Deadline.status == "confirmed",
                Deadline.is_muted.is_(False),
                Deadline.due_at >= now,
            )
            .order_by(Deadline.due_at.asc())
            .limit(25)
        )
    )
    pending = list(
        db.scalars(
            select(Deadline)
            .options(selectinload(Deadline.course))
            .where(Deadline.status == "pending_confirmation", Deadline.is_muted.is_(False))
            .order_by(Deadline.due_at.asc())
            .limit(25)
        )
    )
    announcements = list(
        db.scalars(
            select(Announcement)
            .options(selectinload(Announcement.course))
            .order_by(Announcement.posted_at.desc())
            .limit(15)
        )
    )
    recent_materials = list(
        db.scalars(
            select(Material)
            .options(selectinload(Material.course), selectinload(Material.insight))
            .order_by(func.coalesce(Material.remote_modified_at, Material.updated_at).desc())
            .limit(12)
        )
    )
    flashcards_due_count = (
        db.scalar(select(func.count(Flashcard.id)).where(Flashcard.due_at <= now)) or 0
    )
    focus = build_todays_focus(db, now)
    latest_sync = db.scalar(select(SyncRun).order_by(SyncRun.started_at.desc()).limit(1))

    return DashboardOut(
        courses=[_course_to_out(db, c) for c in courses],
        upcoming_deadlines=[_deadline_to_out(d) for d in upcoming],
        pending_deadlines=[_deadline_to_out(d) for d in pending],
        recent_announcements=[_announcement_to_out(a) for a in announcements],
        recent_materials=[_material_to_out(m) for m in recent_materials],
        flashcards_due_count=flashcards_due_count,
        todays_focus=TodaysFocusOut(
            date_label=focus.date_label,
            items=[
                FocusItemOut(
                    category=i.category,
                    title=i.title,
                    course_shortname=i.course_shortname,
                    detail=i.detail,
                    due_at=i.due_at,
                    course_id=i.course_id,
                )
                for i in focus.items
            ],
        ),
        latest_sync=SyncRunOut.model_validate(latest_sync) if latest_sync else None,
    )


@router.get("/courses", response_model=list[CourseOut])
def list_courses(db: Session = Depends(get_db)) -> list[CourseOut]:
    courses = list(db.scalars(select(Course).order_by(Course.is_active.desc(), Course.shortname.asc())))
    return [_course_to_out(db, c) for c in courses]


@router.get("/courses/{course_id}", response_model=CourseDetailOut)
def get_course_detail(course_id: int, db: Session = Depends(get_db)) -> CourseDetailOut:
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    materials = list(
        db.scalars(
            select(Material)
            .options(selectinload(Material.course), selectinload(Material.insight))
            .where(Material.course_id == course_id)
            .order_by(
                func.coalesce(Material.remote_modified_at, Material.created_at).desc(),
                Material.id.desc(),
            )
        )
    )
    announcements = list(
        db.scalars(
            select(Announcement)
            .options(selectinload(Announcement.course))
            .where(Announcement.course_id == course_id)
            .order_by(Announcement.posted_at.desc())
        )
    )
    deadlines = list(
        db.scalars(
            select(Deadline)
            .options(selectinload(Deadline.course))
            .where(Deadline.course_id == course_id)
            .order_by(Deadline.due_at.asc())
        )
    )
    return CourseDetailOut(
        course=_course_to_out(db, course),
        materials=[_material_to_out(m) for m in materials],
        announcements=[_announcement_to_out(a) for a in announcements],
        deadlines=[_deadline_to_out(d) for d in deadlines],
    )


@router.patch("/courses/{course_id}", response_model=CourseOut)
def update_course(course_id: int, payload: CoursePatch, db: Session = Depends(get_db)) -> CourseOut:
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    if payload.is_active is not None:
        course.is_active = payload.is_active
    if payload.muted_patterns is not None:
        course.muted_patterns = payload.muted_patterns
    if payload.study_mode is not None:
        if payload.study_mode not in ("balanced", "theory", "math"):
            raise HTTPException(status_code=400, detail="study_mode must be balanced, theory, or math")
        course.study_mode = payload.study_mode
    db.commit()
    db.refresh(course)
    return _course_to_out(db, course)


@router.get("/deadlines", response_model=list[DeadlineOut])
def list_deadlines(
    include_muted: bool = Query(default=False),
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[DeadlineOut]:
    stmt = select(Deadline).options(selectinload(Deadline.course)).order_by(Deadline.due_at.asc())
    if not include_muted:
        stmt = stmt.where(Deadline.is_muted.is_(False))
    if status:
        stmt = stmt.where(Deadline.status == status)
    return [_deadline_to_out(d) for d in db.scalars(stmt)]


@router.post("/deadlines", response_model=DeadlineOut, status_code=201)
def create_deadline(payload: DeadlineCreate, db: Session = Depends(get_db)) -> DeadlineOut:
    dl = Deadline(
        course_id=payload.course_id,
        title=payload.title,
        description=payload.description,
        due_at=payload.due_at,
        source_type="manual",
        status=payload.status,
    )
    db.add(dl)
    db.commit()
    db.refresh(dl)
    dl_loaded = db.scalar(
        select(Deadline).options(selectinload(Deadline.course)).where(Deadline.id == dl.id)
    )
    return _deadline_to_out(dl_loaded or dl)


@router.patch("/deadlines/{deadline_id}", response_model=DeadlineOut)
def update_deadline(deadline_id: int, payload: DeadlinePatch, db: Session = Depends(get_db)) -> DeadlineOut:
    dl = db.scalar(
        select(Deadline).options(selectinload(Deadline.course)).where(Deadline.id == deadline_id)
    )
    if not dl:
        raise HTTPException(status_code=404, detail="Deadline not found")
    if payload.title is not None:
        dl.title = payload.title
    if payload.due_at is not None:
        dl.due_at = payload.due_at
    if payload.status is not None:
        dl.status = payload.status
    if payload.is_muted is not None:
        dl.is_muted = payload.is_muted
    db.commit()
    db.refresh(dl)
    return _deadline_to_out(dl)


@router.post("/courses/{course_id}/materials/upload", response_model=MaterialOut, status_code=201)
async def upload_material(
    course_id: int,
    file: UploadFile = File(...),
    section_name: str | None = Query(default="Manual Uploads"),
    db: Session = Depends(get_db),
) -> MaterialOut:
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    content = await file.read()
    filename = file.filename or "upload.bin"
    storage = LocalFileStorage(get_settings().file_storage_dir)
    key = storage.safe_key(course.shortname, filename)
    saved_key, sha256 = storage.save_bytes(key, content)

    mat = Material(
        course_id=course.id,
        section_name=section_name,
        title=filename,
        filename=filename,
        mime_type=file.content_type,
        file_size=len(content),
        storage_key=saved_key,
        content_sha256=sha256,
        doc_type=infer_doc_type(filename, section_name),
    )
    db.add(mat)
    db.commit()
    db.refresh(mat)
    return MaterialOut.model_validate(mat)


@router.get("/materials/{material_id}/download")
def download_material(material_id: int, db: Session = Depends(get_db)):
    mat = db.scalar(select(Material).options(selectinload(Material.course)).where(Material.id == material_id))
    if not mat:
        raise HTTPException(status_code=404, detail="Material not found")

    settings = get_settings()
    storage = LocalFileStorage(settings.file_storage_dir)

    if not mat.storage_key or not storage.get_path(mat.storage_key).exists():
        if not mat.source_url:
            raise HTTPException(status_code=404, detail="No local file or remote source URL available")
        connector = MoodleRestConnector(
            base_url=settings.moodle_base_url,
            token=settings.resolved_moodle_token,
            storage=storage,
        )
        content = connector.download_material_bytes(mat.source_url)
        key = storage.safe_key(mat.course.shortname if mat.course else "course", mat.filename)
        saved_key, sha = storage.save_bytes(key, content)
        mat.storage_key = saved_key
        mat.content_sha256 = sha
        mat.file_size = len(content)
        db.commit()

    return FileResponse(
        path=storage.get_path(mat.storage_key),
        filename=mat.filename,
        media_type=mat.mime_type or "application/octet-stream",
    )


@router.post("/courses/{course_id}/materials/download-all")
def download_all_course_materials(course_id: int, db: Session = Depends(get_db)) -> dict[str, int]:
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    materials = list(db.scalars(select(Material).where(Material.course_id == course_id)))
    settings = get_settings()
    storage = LocalFileStorage(settings.file_storage_dir)
    connector = MoodleRestConnector(
        base_url=settings.moodle_base_url,
        token=settings.resolved_moodle_token,
        storage=storage,
    )

    downloaded = 0
    skipped = 0
    failed = 0
    total_bytes = 0

    for mat in materials:
        if mat.storage_key and storage.get_path(mat.storage_key).exists():
            skipped += 1
            continue
        if not mat.source_url:
            skipped += 1
            continue
        try:
            content = connector.download_material_bytes(mat.source_url)
            key = storage.safe_key(course.shortname, mat.filename)
            saved_key, sha = storage.save_bytes(key, content)
            mat.storage_key = saved_key
            mat.content_sha256 = sha
            mat.file_size = len(content)
            downloaded += 1
            total_bytes += len(content)
        except Exception:
            failed += 1

    db.commit()
    return {
        "downloaded": downloaded,
        "skipped": skipped,
        "failed": failed,
        "total_bytes": total_bytes,
    }


@router.get("/materials/{material_id}/insight", response_model=MaterialInsightOut)
def get_material_insight(material_id: int, db: Session = Depends(get_db)) -> MaterialInsightOut:
    insight = db.scalar(select(MaterialInsight).where(MaterialInsight.material_id == material_id))
    if not insight:
        raise HTTPException(status_code=404, detail="Material has not been analyzed yet")
    return _insight_to_out(insight, was_cached=True)


@router.post("/materials/{material_id}/analyze", response_model=MaterialInsightOut)
def trigger_material_analysis(
    material_id: int,
    force: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> MaterialInsightOut:
    mat = db.scalar(
        select(Material)
        .options(selectinload(Material.course), selectinload(Material.insight))
        .where(Material.id == material_id)
    )
    if not mat:
        raise HTTPException(status_code=404, detail="Material not found")

    try:
        insight, was_cached = analyze_material(db, mat, force=force)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        msg = str(exc)
        if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "quota" in msg.lower():
            raise HTTPException(
                status_code=429,
                detail="Gemini API free-tier rate limit reached. Wait a moment and try again.",
            ) from exc
        if "503" in msg or "UNAVAILABLE" in msg.upper():
            raise HTTPException(
                status_code=503,
                detail="Gemini models are temporarily experiencing high demand. Please retry in a few seconds.",
            ) from exc
        raise HTTPException(status_code=502, detail=f"AI analysis failed: {msg}") from exc

    return _insight_to_out(insight, was_cached=was_cached)


def run_moodle_sync(db: Session, download_files: bool = False) -> SyncRun:
    settings = get_settings()
    prior_succeeded = (
        db.scalar(select(func.count(SyncRun.id)).where(SyncRun.status == "succeeded")) or 0
    )
    run = SyncRun(connector="moodle_rest", status="running", started_at=utcnow())
    db.add(run)
    db.commit()
    db.refresh(run)

    summary = None
    try:
        storage = LocalFileStorage(settings.file_storage_dir)
        connector = MoodleRestConnector(
            base_url=settings.moodle_base_url,
            token=settings.resolved_moodle_token,
            storage=storage,
            download_files=download_files,
        )
        summary = connector.sync(db)
        run.status = "succeeded"
        run.courses_synced = summary.courses_synced
        run.materials_synced = summary.materials_synced
        run.announcements_synced = summary.announcements_synced
        run.deadlines_synced = summary.deadlines_synced
    except Exception as exc:
        db.rollback()
        run = db.get(SyncRun, run.id) or run
        run.status = "failed"
        run.error_message = str(exc)
    finally:
        run.finished_at = utcnow()
        db.commit()
        db.refresh(run)

    if run.status == "succeeded" and summary is not None:
        handle_post_sync_notifications(
            db=db,
            new_assignment_titles=summary.new_assignment_titles,
            new_announcement_titles=summary.new_announcement_titles,
            is_initial_sync=(prior_succeeded == 0),
        )
    return run


@router.post("/sync/moodle", response_model=SyncRunOut)
def trigger_moodle_sync(
    download_files: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> SyncRunOut:
    run = run_moodle_sync(db, download_files=download_files)
    if run.status == "failed":
        raise HTTPException(status_code=502, detail=run.error_message or "Moodle sync failed")
    return SyncRunOut.model_validate(run)


@router.get("/sync/runs", response_model=list[SyncRunOut])
def list_sync_runs(db: Session = Depends(get_db)) -> list[SyncRunOut]:
    runs = list(db.scalars(select(SyncRun).order_by(SyncRun.started_at.desc()).limit(20)))
    return [SyncRunOut.model_validate(r) for r in runs]


# --- Milestone 2B: Study Engine (FSRS Flashcards, Practice Sheets, Formula Sheets) ---


def _flashcard_to_out(fc: Flashcard) -> FlashcardOut:
    return FlashcardOut(
        id=fc.id,
        course_id=fc.course_id,
        course_shortname=fc.course.shortname if fc.course else None,
        material_id=fc.material_id,
        front_markdown=fc.front_markdown,
        back_markdown=fc.back_markdown,
        source_citation=fc.source_citation,
        due_at=fc.due_at,
        reps=fc.reps,
        lapses=fc.lapses,
        last_reviewed_at=fc.last_reviewed_at,
    )


def _practice_sheet_to_out(sheet: PracticeSheet) -> PracticeSheetOut:
    raw = json.loads(sheet.problems_json or "[]")
    problems = [PracticeProblemOut.model_validate(p) for p in raw]
    return PracticeSheetOut(
        id=sheet.id,
        course_id=sheet.course_id,
        course_shortname=sheet.course.shortname if sheet.course else None,
        material_id=sheet.material_id,
        title=sheet.title,
        problems=problems,
        model_name=sheet.model_name,
        created_at=sheet.created_at,
    )


def _handle_ai_error(exc: Exception) -> HTTPException:
    if isinstance(exc, RuntimeError):
        return HTTPException(status_code=400, detail=str(exc))
    msg = str(exc)
    if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "quota" in msg.lower():
        return HTTPException(
            status_code=429,
            detail="Gemini API free-tier rate limit reached. Wait a moment and try again.",
        )
    if "503" in msg or "UNAVAILABLE" in msg.upper():
        return HTTPException(
            status_code=503,
            detail="Gemini models are temporarily experiencing high demand. Please retry in a few seconds.",
        )
    return HTTPException(status_code=502, detail=f"AI generation failed: {msg}")


@router.get("/study/flashcards", response_model=list[FlashcardOut])
def list_flashcards(
    course_id: int | None = Query(default=None),
    due_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[FlashcardOut]:
    stmt = select(Flashcard).options(selectinload(Flashcard.course)).order_by(Flashcard.due_at.asc())
    if course_id is not None:
        stmt = stmt.where(Flashcard.course_id == course_id)
    if due_only:
        stmt = stmt.where(Flashcard.due_at <= datetime.now(timezone.utc))
    return [_flashcard_to_out(fc) for fc in db.scalars(stmt)]


@router.post("/materials/{material_id}/flashcards/generate", response_model=list[FlashcardOut], status_code=201)
def generate_material_flashcards(
    material_id: int,
    count: int = Query(default=8, ge=1, le=20),
    db: Session = Depends(get_db),
) -> list[FlashcardOut]:
    mat = db.scalar(select(Material).options(selectinload(Material.course)).where(Material.id == material_id))
    if not mat:
        raise HTTPException(status_code=404, detail="Material not found")
    try:
        cards = generate_flashcards_for_material(db, mat, count=count)
    except Exception as exc:
        raise _handle_ai_error(exc) from exc
    return [_flashcard_to_out(fc) for fc in cards]


@router.post("/study/flashcards/{card_id}/review", response_model=FlashcardOut)
def review_flashcard(
    card_id: int,
    payload: FlashcardReviewIn,
    db: Session = Depends(get_db),
) -> FlashcardOut:
    fc = db.scalar(select(Flashcard).options(selectinload(Flashcard.course)).where(Flashcard.id == card_id))
    if not fc:
        raise HTTPException(status_code=404, detail="Flashcard not found")
    try:
        apply_fsrs_review(fc, payload.rating)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    db.refresh(fc)
    return _flashcard_to_out(fc)


@router.delete("/study/flashcards/{card_id}", status_code=204)
def delete_flashcard(card_id: int, db: Session = Depends(get_db)) -> Response:
    fc = db.get(Flashcard, card_id)
    if not fc:
        raise HTTPException(status_code=404, detail="Flashcard not found")
    db.delete(fc)
    db.commit()
    return Response(status_code=204)


@router.delete("/materials/{material_id}/flashcards")
def delete_material_flashcards(material_id: int, db: Session = Depends(get_db)) -> dict[str, int]:
    cards = list(db.scalars(select(Flashcard).where(Flashcard.material_id == material_id)))
    for fc in cards:
        db.delete(fc)
    db.commit()
    return {"deleted": len(cards)}


@router.get("/study/practice-sheets", response_model=list[PracticeSheetOut])
def list_practice_sheets(
    course_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[PracticeSheetOut]:
    stmt = (
        select(PracticeSheet)
        .options(selectinload(PracticeSheet.course))
        .order_by(PracticeSheet.created_at.desc())
    )
    if course_id is not None:
        stmt = stmt.where(PracticeSheet.course_id == course_id)
    return [_practice_sheet_to_out(s) for s in db.scalars(stmt)]


@router.post("/materials/{material_id}/practice-sheet/generate", response_model=PracticeSheetOut, status_code=201)
def generate_material_practice_sheet(
    material_id: int,
    count: int = Query(default=5, ge=1, le=10),
    db: Session = Depends(get_db),
) -> PracticeSheetOut:
    mat = db.scalar(select(Material).options(selectinload(Material.course)).where(Material.id == material_id))
    if not mat:
        raise HTTPException(status_code=404, detail="Material not found")
    try:
        sheet = generate_practice_sheet_for_material(db, mat, count=count)
    except Exception as exc:
        raise _handle_ai_error(exc) from exc
    loaded = db.scalar(
        select(PracticeSheet).options(selectinload(PracticeSheet.course)).where(PracticeSheet.id == sheet.id)
    )
    return _practice_sheet_to_out(loaded or sheet)


@router.post("/materials/{material_id}/assignment-prompt", response_model=AssignmentPromptOut)
def build_assignment_study_prompt(
    material_id: int,
    force: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> AssignmentPromptOut:
    mat = db.scalar(select(Material).options(selectinload(Material.course)).where(Material.id == material_id))
    if not mat:
        raise HTTPException(status_code=404, detail="Material not found")
    try:
        prompt_text, model_name, was_cached = generate_assignment_prompt_for_material(db, mat, force=force)
    except Exception as exc:
        raise _handle_ai_error(exc) from exc
    return AssignmentPromptOut(
        material_id=mat.id,
        prompt_text=prompt_text,
        model_name=model_name,
        was_cached=was_cached,
    )


@router.get("/calendar/subscription", response_model=CalendarSubscriptionOut)
def get_calendar_subscription() -> CalendarSubscriptionOut:
    tok = get_settings().ical_feed_token.strip() or None
    return CalendarSubscriptionOut(
        feed_path="/api/v1/calendar/feed.ics",
        token=tok,
        has_token=bool(tok),
    )


@router.post("/announcements/scan", response_model=AnnouncementScanOut)
def scan_announcements(
    course_id: int | None = Query(default=None),
    force: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> AnnouncementScanOut:
    try:
        res = scan_announcements_for_deadlines(db, course_id=course_id, force=force)
    except Exception as exc:
        raise _handle_ai_error(exc) from exc
    return AnnouncementScanOut(
        scanned_count=res.scanned_count,
        deadlines_found=res.deadlines_found,
        model_name=res.model_name,
    )


@router.delete("/study/practice-sheets/{sheet_id}", status_code=204)
def delete_practice_sheet(sheet_id: int, db: Session = Depends(get_db)) -> Response:
    sheet = db.get(PracticeSheet, sheet_id)
    if not sheet:
        raise HTTPException(status_code=404, detail="Practice sheet not found")
    db.delete(sheet)
    db.commit()
    return Response(status_code=204)


@router.get("/courses/{course_id}/formula-sheet", response_model=CourseFormulaSheetOut)
def get_course_formula_sheet(course_id: int, db: Session = Depends(get_db)) -> CourseFormulaSheetOut:
    sheet = db.scalar(select(CourseFormulaSheet).where(CourseFormulaSheet.course_id == course_id))
    if not sheet:
        raise HTTPException(status_code=404, detail="Formula sheet not compiled yet")
    return CourseFormulaSheetOut.model_validate(sheet, from_attributes=True)


@router.post("/courses/{course_id}/formula-sheet/generate", response_model=CourseFormulaSheetOut)
def compile_course_formula_sheet(course_id: int, db: Session = Depends(get_db)) -> CourseFormulaSheetOut:
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    try:
        sheet = generate_course_formula_sheet(db, course)
    except Exception as exc:
        raise _handle_ai_error(exc) from exc
    return CourseFormulaSheetOut.model_validate(sheet, from_attributes=True)


# --- Milestone 3: Grounded "Ask Lectio" Assistant & Email Drafter ---


def _assistant_msg_to_out(m: AssistantMessage) -> AssistantMessageOut:
    draft = None
    if m.email_draft_json:
        try:
            draft = EmailDraftOut.model_validate(json.loads(m.email_draft_json))
        except Exception:
            draft = None
    citations: list[str] = []
    if m.citations_json:
        try:
            parsed = json.loads(m.citations_json)
            if isinstance(parsed, list):
                citations = [str(x) for x in parsed]
        except Exception:
            citations = []
    return AssistantMessageOut(
        id=m.id,
        course_id=m.course_id,
        role=m.role,
        mode=m.mode,
        content_markdown=m.content_markdown,
        email_draft=draft,
        citations=citations,
        model_name=m.model_name,
        created_at=m.created_at,
    )


@router.get("/assistant/messages", response_model=list[AssistantMessageOut])
def list_assistant_messages(
    course_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[AssistantMessageOut]:
    stmt = select(AssistantMessage).order_by(AssistantMessage.created_at.asc(), AssistantMessage.id.asc())
    if course_id is not None:
        stmt = stmt.where(AssistantMessage.course_id == course_id)
    else:
        stmt = stmt.where(AssistantMessage.course_id.is_(None))
    return [_assistant_msg_to_out(m) for m in db.scalars(stmt)]


@router.post("/assistant/ask", response_model=AssistantMessageOut, status_code=201)
def post_assistant_ask(
    payload: AssistantAskIn,
    db: Session = Depends(get_db),
) -> AssistantMessageOut:
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")
    try:
        reply = ask_lectio(
            db=db,
            message=payload.message,
            course_id=payload.course_id,
            mode=payload.mode,
        )
    except Exception as exc:
        raise _handle_ai_error(exc) from exc
    return _assistant_msg_to_out(reply)


@router.delete("/assistant/messages/{message_id}", status_code=204)
def delete_assistant_message(message_id: int, db: Session = Depends(get_db)) -> Response:
    msg = db.get(AssistantMessage, message_id)
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")
    db.delete(msg)
    db.commit()
    return Response(status_code=204)


@router.delete("/assistant/messages")
def clear_assistant_messages(
    course_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    stmt = select(AssistantMessage)
    if course_id is not None:
        stmt = stmt.where(AssistantMessage.course_id == course_id)
    else:
        stmt = stmt.where(AssistantMessage.course_id.is_(None))
    msgs = list(db.scalars(stmt))
    for m in msgs:
        db.delete(m)
    db.commit()
    return {"deleted": len(msgs)}


# --- Student Profile (Personal metadata for emails & assistant context) ---


@router.get("/profile", response_model=StudentProfileOut)
def get_student_profile(db: Session = Depends(get_db)) -> StudentProfileOut:
    profile = db.scalar(select(StudentProfile).limit(1))
    if not profile:
        return StudentProfileOut()
    return StudentProfileOut.model_validate(profile, from_attributes=True)


@router.put("/profile", response_model=StudentProfileOut)
def upsert_student_profile(
    payload: StudentProfileIn,
    db: Session = Depends(get_db),
) -> StudentProfileOut:
    profile = db.scalar(select(StudentProfile).limit(1))
    if profile is None:
        profile = StudentProfile(updated_at=utcnow())
        db.add(profile)

    profile.full_name = (payload.full_name or "").strip() or None
    profile.student_id = (payload.student_id or "").strip() or None
    profile.concordia_email = (payload.concordia_email or "").strip() or None
    profile.program = (payload.program or "").strip() or None
    profile.advisor_name = (payload.advisor_name or "").strip() or None
    profile.advisor_email = (payload.advisor_email or "").strip() or None
    profile.updated_at = utcnow()
    db.commit()
    db.refresh(profile)
    return StudentProfileOut.model_validate(profile, from_attributes=True)


# --- Proactive Notification Settings & Logs ---


@router.get("/notifications/settings", response_model=NotificationSettingsOut)
def get_notification_settings(db: Session = Depends(get_db)) -> NotificationSettingsOut:
    row = get_or_default_notification_settings(db)
    return NotificationSettingsOut.model_validate(row, from_attributes=True)


@router.put("/notifications/settings", response_model=NotificationSettingsOut)
def update_notification_settings(
    payload: NotificationSettingsIn,
    db: Session = Depends(get_db),
) -> NotificationSettingsOut:
    row = db.scalar(select(NotificationSettings).limit(1))
    if row is None:
        row = NotificationSettings(updated_at=utcnow())
        db.add(row)

    row.discord_webhook_url = (payload.discord_webhook_url or "").strip() or None
    if payload.app_public_url and payload.app_public_url.strip():
        row.app_public_url = payload.app_public_url.strip().rstrip("/")
    row.notify_new_assignments = payload.notify_new_assignments
    row.notify_new_announcements = payload.notify_new_announcements
    row.notify_deadline_24h = payload.notify_deadline_24h
    row.notify_morning_brief = payload.notify_morning_brief
    row.auto_scan_announcements = payload.auto_scan_announcements
    row.morning_brief_hour = max(0, min(23, payload.morning_brief_hour))
    row.quiet_start_hour = max(0, min(23, payload.quiet_start_hour))
    row.quiet_end_hour = max(0, min(23, payload.quiet_end_hour))
    row.timezone = (payload.timezone or "America/Toronto").strip()
    row.updated_at = utcnow()
    db.commit()
    db.refresh(row)
    return NotificationSettingsOut.model_validate(row, from_attributes=True)


@router.post("/notifications/test")
def trigger_test_notification(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        send_test_notification(db)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Discord webhook failed: {exc}") from exc
    return {"status": "sent"}


@router.get("/notifications/logs", response_model=list[NotificationLogOut])
def list_notification_logs(db: Session = Depends(get_db)) -> list[NotificationLogOut]:
    rows = list(db.scalars(select(NotificationLog).order_by(NotificationLog.sent_at.desc()).limit(15)))
    return [NotificationLogOut.model_validate(r) for r in rows]


# --- Weekly Class Schedule & Screenshot Import ---


def _session_to_out(s: ClassSession) -> ClassSessionOut:
    try:
        ex = json.loads(s.excluded_dates_json or "[]")
        if not isinstance(ex, list):
            ex = []
    except Exception:
        ex = []
    return ClassSessionOut(
        id=s.id,
        course_code=s.course_code,
        course_title=s.course_title,
        section=s.section,
        component=s.component,
        day_of_week=s.day_of_week,
        start_time=s.start_time,
        end_time=s.end_time,
        location=s.location,
        term=s.term,
        start_date=s.start_date,
        end_date=s.end_date,
        excluded_dates=[str(x) for x in ex],
        timezone=s.timezone,
    )


@router.get("/schedule/sessions", response_model=list[ClassSessionOut])
def list_schedule_sessions(
    term: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[ClassSessionOut]:
    stmt = select(ClassSession).order_by(
        ClassSession.day_of_week.asc(), ClassSession.start_time.asc(), ClassSession.course_code.asc()
    )
    if term:
        stmt = stmt.where(ClassSession.term == term)
    return [_session_to_out(s) for s in db.scalars(stmt)]


@router.post("/schedule/sessions", response_model=ClassSessionOut, status_code=201)
def create_schedule_session(
    payload: ClassSessionCreate,
    db: Session = Depends(get_db),
) -> ClassSessionOut:
    row = ClassSession(
        course_code=payload.course_code.strip().upper(),
        course_title=payload.course_title,
        section=payload.section,
        component=payload.component,
        day_of_week=payload.day_of_week,
        start_time=payload.start_time,
        end_time=payload.end_time,
        location=payload.location,
        term=payload.term,
        start_date=payload.start_date,
        end_date=payload.end_date,
        excluded_dates_json=json.dumps(payload.excluded_dates) if payload.excluded_dates else None,
        timezone=payload.timezone,
        created_at=utcnow(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _session_to_out(row)


@router.patch("/schedule/sessions/{session_id}", response_model=ClassSessionOut)
def update_schedule_session(
    session_id: int,
    payload: ClassSessionPatch,
    db: Session = Depends(get_db),
) -> ClassSessionOut:
    row = db.get(ClassSession, session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Class session not found")
    if payload.location is not None:
        row.location = payload.location.strip() or None
    if payload.section is not None:
        row.section = payload.section.strip() or None
    if payload.component is not None:
        row.component = payload.component
    if payload.day_of_week is not None:
        row.day_of_week = payload.day_of_week
    if payload.start_time is not None:
        row.start_time = payload.start_time
    if payload.end_time is not None:
        row.end_time = payload.end_time
    db.commit()
    db.refresh(row)
    return _session_to_out(row)


@router.delete("/schedule/sessions/{session_id}", status_code=204)
def delete_schedule_session(session_id: int, db: Session = Depends(get_db)) -> Response:
    row = db.get(ClassSession, session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Class session not found")
    db.delete(row)
    db.commit()
    return Response(status_code=204)


@router.post("/schedule/import-image", response_model=list[ClassSessionOut], status_code=201)
async def import_schedule_image(
    file: UploadFile = File(...),
    term: str = Query(default="Winter 2027"),
    start_date: str = Query(default="2027-01-11"),
    end_date: str = Query(default="2027-04-12"),
    db: Session = Depends(get_db),
) -> list[ClassSessionOut]:
    content = await file.read()
    try:
        rows = import_schedule_from_image(
            db=db,
            image_bytes=content,
            mime_type=file.content_type or "image/png",
            default_term=term,
            default_start_date=start_date,
            default_end_date=end_date,
        )
    except Exception as exc:
        raise _handle_ai_error(exc) from exc
    return [_session_to_out(r) for r in rows]
