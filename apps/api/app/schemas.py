from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    moodle_id: int | None
    shortname: str
    fullname: str
    term: str | None
    study_mode: str = "balanced"
    is_active: bool
    muted_patterns: str | None
    material_count: int = 0
    announcement_count: int = 0
    deadline_count: int = 0


class CoursePatch(BaseModel):
    is_active: bool | None = None
    muted_patterns: str | None = None
    study_mode: str | None = None


class MaterialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    course_shortname: str | None = None
    moodle_module_id: int | None
    section_name: str | None
    title: str
    filename: str
    mime_type: str | None
    file_size: int | None
    source_url: str | None
    storage_key: str | None
    content_sha256: str | None
    doc_type: str
    has_insight: bool = False
    is_stale: bool = False
    remote_modified_at: datetime | None
    updated_at: datetime


class AnnouncementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    course_shortname: str | None = None
    title: str
    body_text: str
    author: str | None
    source_url: str | None
    posted_at: datetime
    is_scanned: bool = False


class AnnouncementScanOut(BaseModel):
    scanned_count: int
    deadlines_found: int
    model_name: str | None = None


class DeadlineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int | None
    course_shortname: str | None = None
    title: str
    description: str | None
    due_at: datetime
    source_type: str
    source_url: str | None
    source_citation: str | None = None
    confidence: float | None = None
    status: str
    is_muted: bool


class DeadlineCreate(BaseModel):
    course_id: int | None = None
    title: str
    description: str | None = None
    due_at: datetime
    status: str = "confirmed"


class DeadlinePatch(BaseModel):
    title: str | None = None
    due_at: datetime | None = None
    status: str | None = None
    is_muted: bool | None = None


class SyncRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    connector: str
    status: str
    courses_synced: int
    materials_synced: int
    announcements_synced: int
    deadlines_synced: int
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None


class MaterialInsightOut(BaseModel):
    id: int
    material_id: int
    doc_type_classified: str
    summary_markdown: str
    key_topics: list[str]
    assignment_prompt: str | None = None
    extracted_deadlines_count: int
    model_name: str
    was_cached: bool = False
    updated_at: datetime


class AssignmentPromptOut(BaseModel):
    material_id: int
    prompt_text: str
    model_name: str
    was_cached: bool = False


class CalendarSubscriptionOut(BaseModel):
    feed_path: str
    classes_feed_path: str = "/api/v1/calendar/classes.ics"
    token: str | None = None
    has_token: bool = False


class CourseDetailOut(BaseModel):
    course: CourseOut
    materials: list[MaterialOut]
    announcements: list[AnnouncementOut]
    deadlines: list[DeadlineOut]


class FocusItemOut(BaseModel):
    category: str
    title: str
    course_shortname: str | None = None
    detail: str
    due_at: datetime | None = None
    course_id: int | None = None


class TodaysFocusOut(BaseModel):
    date_label: str
    items: list[FocusItemOut] = []


class DashboardOut(BaseModel):
    courses: list[CourseOut]
    upcoming_deadlines: list[DeadlineOut]
    pending_deadlines: list[DeadlineOut]
    recent_announcements: list[AnnouncementOut]
    recent_materials: list[MaterialOut] = []
    flashcards_due_count: int = 0
    todays_focus: TodaysFocusOut | None = None
    latest_sync: SyncRunOut | None


class FlashcardOut(BaseModel):
    id: int
    course_id: int
    course_shortname: str | None = None
    material_id: int | None
    front_markdown: str
    back_markdown: str
    source_citation: str | None
    due_at: datetime
    reps: int
    lapses: int
    last_reviewed_at: datetime | None


class FlashcardReviewIn(BaseModel):
    rating: str


class PracticeProblemOut(BaseModel):
    prompt_markdown: str
    difficulty: str
    hint_1: str
    hint_2: str
    solution_markdown: str
    source_citation: str


class PracticeSheetOut(BaseModel):
    id: int
    course_id: int
    course_shortname: str | None = None
    material_id: int | None
    title: str
    problems: list[PracticeProblemOut]
    model_name: str
    created_at: datetime


class CourseFormulaSheetOut(BaseModel):
    id: int
    course_id: int
    content_markdown: str
    source_materials_count: int
    model_name: str
    updated_at: datetime


class EmailDraftOut(BaseModel):
    to_hint: str
    subject: str
    body: str


class AssistantMessageOut(BaseModel):
    id: int
    course_id: int | None
    role: str
    mode: str
    content_markdown: str
    email_draft: EmailDraftOut | None = None
    citations: list[str] = []
    model_name: str | None = None
    created_at: datetime


class AssistantAskIn(BaseModel):
    message: str
    course_id: int | None = None
    mode: str = "qa"


class StudentProfileOut(BaseModel):
    full_name: str | None = None
    student_id: str | None = None
    concordia_email: str | None = None
    program: str | None = None
    advisor_name: str | None = None
    advisor_email: str | None = None
    updated_at: datetime | None = None


class StudentProfileIn(BaseModel):
    full_name: str | None = None
    student_id: str | None = None
    concordia_email: str | None = None
    program: str | None = None
    advisor_name: str | None = None
    advisor_email: str | None = None


class NotificationSettingsOut(BaseModel):
    discord_webhook_url: str | None = None
    app_public_url: str = "https://lectio.myjumplog.com"
    notify_new_assignments: bool = True
    notify_new_announcements: bool = True
    notify_deadline_24h: bool = True
    notify_morning_brief: bool = False
    auto_scan_announcements: bool = True
    morning_brief_hour: int = 8
    quiet_start_hour: int = 23
    quiet_end_hour: int = 7
    timezone: str = "America/Toronto"
    updated_at: datetime | None = None


class NotificationSettingsIn(BaseModel):
    discord_webhook_url: str | None = None
    app_public_url: str | None = None
    notify_new_assignments: bool = True
    notify_new_announcements: bool = True
    notify_deadline_24h: bool = True
    notify_morning_brief: bool = False
    auto_scan_announcements: bool = True
    morning_brief_hour: int = 8
    quiet_start_hour: int = 23
    quiet_end_hour: int = 7
    timezone: str = "America/Toronto"


class NotificationLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_key: str
    channel: str
    title: str
    status: str
    error_message: str | None = None
    sent_at: datetime


class ClassSessionOut(BaseModel):
    id: int
    course_code: str
    course_title: str | None = None
    section: str | None = None
    component: str
    day_of_week: int | None = None
    start_time: str | None = None
    end_time: str | None = None
    location: str | None = None
    term: str
    start_date: str
    end_date: str
    excluded_dates: list[str] = []
    timezone: str = "America/Toronto"


class ClassSessionCreate(BaseModel):
    course_code: str
    course_title: str | None = None
    section: str | None = None
    component: str = "Lecture"
    day_of_week: int | None = None
    start_time: str | None = None
    end_time: str | None = None
    location: str | None = None
    term: str = "Winter 2027"
    start_date: str = "2027-01-11"
    end_date: str = "2027-04-12"
    excluded_dates: list[str] = []
    timezone: str = "America/Toronto"


class ClassSessionPatch(BaseModel):
    location: str | None = None
    section: str | None = None
    component: str | None = None
    day_of_week: int | None = None
    start_time: str | None = None
    end_time: str | None = None
