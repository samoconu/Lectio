from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.db import get_db
from app.main import create_app
from app.models import Base, Course


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("FILE_STORAGE_DIR", str(tmp_path / "files"))
    monkeypatch.setenv("SYNC_INTERVAL_MINUTES", "0")
    monkeypatch.setenv("LECTIO_ACCESS_PASSWORD", "")
    monkeypatch.setenv("ICAL_FEED_TOKEN", "")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    get_settings.cache_clear()

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    app = create_app()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestingSession() as db:
        db.add(
            Course(
                moodle_id=189624,
                shortname="COMP-348-2262-U",
                fullname="COMP 348 U 2262 (Fall 2026)",
                term="Fall 2026",
            )
        )
        db.commit()

    with TestClient(app) as tc:
        yield tc


def test_health_and_dashboard(client: TestClient):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}

    dash = client.get("/api/v1/dashboard")
    assert dash.status_code == 200
    body = dash.json()
    assert len(body["courses"]) == 1
    assert body["courses"][0]["shortname"] == "COMP-348-2262-U"


def test_deadline_lifecycle_and_ical_feed(client: TestClient):
    courses = client.get("/api/v1/courses").json()
    course_id = courses[0]["id"]
    due = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()

    created = client.post(
        "/api/v1/deadlines",
        json={"course_id": course_id, "title": "Assignment 1", "due_at": due},
    )
    assert created.status_code == 201
    dl = created.json()
    assert dl["status"] == "confirmed"

    # Confirmed deadline should appear in .ics feed
    ics = client.get("/api/v1/calendar/feed.ics")
    assert ics.status_code == 200
    assert "text/calendar" in ics.headers["content-type"]
    assert "Assignment 1" in ics.text

    # Muting removes it from .ics feed
    patched = client.patch(f"/api/v1/deadlines/{dl['id']}", json={"is_muted": True})
    assert patched.status_code == 200
    assert patched.json()["is_muted"] is True

    ics_after = client.get("/api/v1/calendar/feed.ics")
    assert "Assignment 1" not in ics_after.text


def test_manual_material_upload_and_download(client: TestClient):
    course_id = client.get("/api/v1/courses").json()[0]["id"]
    up = client.post(
        f"/api/v1/courses/{course_id}/materials/upload",
        files={"file": ("Lecture_01_Slides.pdf", b"%PDF-1.4 fake content", "application/pdf")},
    )
    assert up.status_code == 201
    mat = up.json()
    assert mat["doc_type"] == "lecture"
    assert len(mat["content_sha256"]) == 64

    dl = client.get(f"/api/v1/materials/{mat['id']}/download")
    assert dl.status_code == 200
    assert dl.content == b"%PDF-1.4 fake content"


def test_ai_material_analysis_caching_and_confirmation_inbox(client: TestClient, monkeypatch):
    from app.domains.ai import analyzer as ai_analyzer

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    from app.core.config import get_settings

    get_settings.cache_clear()

    course_id = client.get("/api/v1/courses").json()[0]["id"]
    # Switch course study mode to math
    patched_course = client.patch(f"/api/v1/courses/{course_id}", json={"study_mode": "math"})
    assert patched_course.status_code == 200
    assert patched_course.json()["study_mode"] == "math"

    up = client.post(
        f"/api/v1/courses/{course_id}/materials/upload",
        files={"file": ("Course_Outline.txt", b"Midterm exam is on 2026-10-20.", "text/plain")},
    )
    mat_id = up.json()["id"]

    calls = {"count": 0}

    def fake_gemini(**kwargs):
        calls["count"] += 1
        return (
            ai_analyzer.MaterialAnalysisResult(
                doc_type="syllabus",
                summary_markdown="## Overview\n- Midterm worth 30% [Page 1]",
                key_topics=["Grading", "Midterm"],
                extracted_deadlines=[
                    ai_analyzer.ExtractedDeadlineSchema(
                        title="Midterm Exam",
                        due_at_iso="2026-10-20",
                        description="Worth 30%",
                        source_citation="Page 1",
                        confidence=0.95,
                    )
                ],
            ),
            "gemini-3.5-flash-lite",
        )

    monkeypatch.setattr(ai_analyzer, "run_gemini_analysis", fake_gemini)

    # First call invokes Gemini and queues pending_confirmation deadline
    res1 = client.post(f"/api/v1/materials/{mat_id}/analyze")
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["doc_type_classified"] == "syllabus"
    assert body1["was_cached"] is False
    assert body1["extracted_deadlines_count"] == 1
    assert calls["count"] == 1

    # Second call uses SHA-256 cache (0 Gemini calls)
    res2 = client.post(f"/api/v1/materials/{mat_id}/analyze")
    assert res2.status_code == 200
    assert res2.json()["was_cached"] is True
    assert calls["count"] == 1

    # Pending deadline must NOT appear in .ics feed until confirmed
    ics_before = client.get("/api/v1/calendar/feed.ics").text
    assert "Midterm Exam" not in ics_before

    dash = client.get("/api/v1/dashboard").json()
    assert len(dash["pending_deadlines"]) == 1
    pending_dl = dash["pending_deadlines"][0]
    assert pending_dl["source_citation"] == "Course_Outline.txt · Page 1"
    assert pending_dl["confidence"] == 0.95

    # Confirming puts it into the .ics feed
    confirm = client.patch(f"/api/v1/deadlines/{pending_dl['id']}", json={"status": "confirmed"})
    assert confirm.status_code == 200
    ics_after = client.get("/api/v1/calendar/feed.ics").text
    assert "Midterm Exam" in ics_after


def test_study_engine_fsrs_practice_and_formula_sheet(client: TestClient, monkeypatch):
    from app.core.config import get_settings
    from app.domains.ai import analyzer as ai_analyzer
    from app.domains.ai import study_generators as sg

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    get_settings.cache_clear()

    course_id = client.get("/api/v1/courses").json()[0]["id"]
    up = client.post(
        f"/api/v1/courses/{course_id}/materials/upload",
        files={"file": ("Lecture_Bayes.txt", b"Bayes theorem: P(A|B) = P(B|A)P(A)/P(B)", "text/plain")},
    )
    mat_id = up.json()["id"]

    # Mock Gemini structured calls for flashcards, practice sheet, analysis, and formula sheet
    def fake_structured(contents, schema, **kwargs):
        if schema is sg.FlashcardBatchSchema:
            return (
                sg.FlashcardBatchSchema(
                    cards=[
                        sg.FlashcardItemSchema(
                            front_markdown="State Bayes' Theorem.",
                            back_markdown="$P(A|B) = \\frac{P(B|A)P(A)}{P(B)}$",
                            source_citation="Page 1",
                        )
                    ]
                ),
                "gemini-3.5-flash-lite",
            )
        if schema is sg.PracticeSheetSchema:
            return (
                sg.PracticeSheetSchema(
                    title="Bayes Theorem Practice",
                    problems=[
                        sg.PracticeProblemSchema(
                            prompt_markdown="Compute $P(A|B)$ given $P(A)=0.2, P(B|A)=0.5, P(B)=0.25$.",
                            difficulty="foundation",
                            hint_1="Use Bayes' Theorem.",
                            hint_2="Multiply $P(B|A)$ and $P(A)$, then divide by $P(B)$.",
                            solution_markdown="$P(A|B) = \\frac{0.5 \\times 0.2}{0.25} = 0.4$.",
                            source_citation="Page 1",
                        )
                    ],
                ),
                "gemini-3.5-flash-lite",
            )
        return (
            sg.FormulaSheetSchema(content_markdown="## Probability\n- $P(A|B) = \\frac{P(B|A)P(A)}{P(B)}$"),
            "gemini-3.5-flash-lite",
        )

    monkeypatch.setattr(sg, "_call_gemini_structured", fake_structured)
    monkeypatch.setattr(
        ai_analyzer,
        "run_gemini_analysis",
        lambda **kwargs: (
            ai_analyzer.MaterialAnalysisResult(
                doc_type="lecture",
                summary_markdown="Bayes theorem [Page 1]",
                key_topics=["Bayes"],
                extracted_deadlines=[],
            ),
            "gemini-3.5-flash-lite",
        ),
    )

    # 1. Generate FSRS flashcards and review with "good"
    gen_fc = client.post(f"/api/v1/materials/{mat_id}/flashcards/generate?count=3")
    assert gen_fc.status_code == 201
    cards = gen_fc.json()
    assert len(cards) == 1
    card_id = cards[0]["id"]

    dash_before = client.get("/api/v1/dashboard").json()
    assert dash_before["flashcards_due_count"] == 1

    reviewed = client.post(f"/api/v1/study/flashcards/{card_id}/review", json={"rating": "good"})
    assert reviewed.status_code == 200
    assert reviewed.json()["reps"] == 1

    # 2. Generate Practice Sheet
    gen_ps = client.post(f"/api/v1/materials/{mat_id}/practice-sheet/generate?count=2")
    assert gen_ps.status_code == 201
    assert gen_ps.json()["title"] == "Bayes Theorem Practice"
    assert len(gen_ps.json()["problems"]) == 1

    # 3. Analyze material then compile Course Formula Sheet
    assert client.post(f"/api/v1/materials/{mat_id}/analyze").status_code == 200
    fs = client.post(f"/api/v1/courses/{course_id}/formula-sheet/generate")
    assert fs.status_code == 200
    assert "Probability" in fs.json()["content_markdown"]

    # 4. Build and cache Assignment Reference Prompt
    monkeypatch.setattr(
        sg,
        "_call_gemini_structured",
        lambda contents, schema, **kwargs: (
            sg.AssignmentPromptSchema(prompt_text="Solve Bayes assignment step-by-step with test cases."),
            "gemini-3.5-flash-lite",
        ),
    )
    ap1 = client.post(f"/api/v1/materials/{mat_id}/assignment-prompt")
    assert ap1.status_code == 200
    assert ap1.json()["was_cached"] is False
    assert "step-by-step" in ap1.json()["prompt_text"]

    ap2 = client.post(f"/api/v1/materials/{mat_id}/assignment-prompt")
    assert ap2.status_code == 200
    assert ap2.json()["was_cached"] is True

    # 5. Calendar subscription metadata endpoint
    sub = client.get("/api/v1/calendar/subscription")
    assert sub.status_code == 200
    assert sub.json()["feed_path"] == "/api/v1/calendar/feed.ics"


def test_assistant_qa_and_email_drafter(client: TestClient, monkeypatch):
    from app.core.config import get_settings
    from app.domains.ai import assistant as ai_assistant

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    get_settings.cache_clear()

    def fake_structured(contents, schema, **kwargs):
        if schema is ai_assistant.AssistantEmailResult:
            return (
                ai_assistant.AssistantEmailResult(
                    notes_markdown="Review your student ID before sending.",
                    draft=ai_assistant.EmailDraftPayload(
                        to_hint="COMP 348 Professor",
                        subject="COMP 348 — Question about Assignment 1",
                        body="Hello Professor,\n\nI have a quick question about Assignment 1.\n\nBest,\n[Student ID]",
                    ),
                    citations=["COMP-348-2262-U"],
                ),
                "gemini-3.5-flash-lite",
            )
        return (
            ai_assistant.AssistantQAResult(
                answer_markdown="Reluctance $R_m$ opposes magnetic flux [Page 1].",
                citations=["Lecture_01.pdf · Page 1"],
            ),
            "gemini-3.5-flash-lite",
        )

    monkeypatch.setattr(ai_assistant, "_call_gemini_structured", fake_structured)

    qa = client.post("/api/v1/assistant/ask", json={"message": "Explain reluctance", "mode": "qa"})
    assert qa.status_code == 201
    assert "Reluctance" in qa.json()["content_markdown"]
    assert qa.json()["citations"] == ["Lecture_01.pdf · Page 1"]

    em = client.post(
        "/api/v1/assistant/ask",
        json={"message": "Draft an email to my COMP 348 prof", "mode": "email_draft"},
    )
    assert em.status_code == 201
    assert em.json()["email_draft"]["subject"] == "COMP 348 — Question about Assignment 1"

    msgs = client.get("/api/v1/assistant/messages").json()
    assert len(msgs) == 4  # 2 user + 2 assistant

    # Delete a single message
    del_one = client.delete(f"/api/v1/assistant/messages/{msgs[0]['id']}")
    assert del_one.status_code == 204
    assert len(client.get("/api/v1/assistant/messages").json()) == 3

    cleared = client.delete("/api/v1/assistant/messages")
    assert cleared.status_code == 200
    assert cleared.json()["deleted"] == 3

    # Save and retrieve Student Profile
    saved = client.put(
        "/api/v1/profile",
        json={
            "full_name": "Samo Test",
            "student_id": "40123456",
            "concordia_email": "samo@live.concordia.ca",
            "program": "BEng Software Engineering",
        },
    )
    assert saved.status_code == 200
    assert saved.json()["student_id"] == "40123456"
    fetched = client.get("/api/v1/profile").json()
    assert fetched["full_name"] == "Samo Test"


def test_optional_single_user_auth_and_ical_token(client: TestClient, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("LECTIO_ACCESS_PASSWORD", "super-secret-pass")
    monkeypatch.setenv("LECTIO_SESSION_SECRET", "test-signing-key")
    monkeypatch.setenv("ICAL_FEED_TOKEN", "cal-token-123")
    get_settings.cache_clear()

    try:
        # Protected route rejects unauthenticated requests
        assert client.get("/api/v1/dashboard").status_code == 401
        assert client.get("/api/v1/auth/me").json() == {"auth_enabled": True, "authenticated": False}

        # iCal feed requires valid token when ICAL_FEED_TOKEN is set
        assert client.get("/api/v1/calendar/feed.ics").status_code == 401
        assert client.get("/api/v1/calendar/feed.ics?token=cal-token-123").status_code == 200

        # Wrong password rejected
        assert client.post("/api/v1/auth/login", json={"password": "wrong"}).status_code == 401

        # Correct password sets HttpOnly session cookie and unlocks dashboard
        login = client.post("/api/v1/auth/login", json={"password": "super-secret-pass"})
        assert login.status_code == 200
        assert client.get("/api/v1/dashboard").status_code == 200
        assert client.get("/api/v1/auth/me").json() == {"auth_enabled": True, "authenticated": True}
    finally:
        monkeypatch.delenv("LECTIO_ACCESS_PASSWORD", raising=False)
        monkeypatch.delenv("ICAL_FEED_TOKEN", raising=False)
        get_settings.cache_clear()


def test_announcement_date_scanner_idempotent_and_ical(client: TestClient, monkeypatch):
    from app.core.config import get_settings
    from app.domains.ai import announcement_scanner as scanner
    from app.models import Announcement

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    get_settings.cache_clear()

    # Seed an unscanned announcement via the test DB override
    course_id = client.get("/api/v1/courses").json()[0]["id"]
    override_gen = client.app.dependency_overrides[get_db]
    db = next(override_gen())
    try:
        ann = Announcement(
            course_id=course_id,
            moodle_discussion_id=99901,
            title="Midterm Official Date",
            body_text="The midterm exam is scheduled for October 15, 2026 at 3:00 PM in H-937.",
            author="Prof. Smith",
            posted_at=datetime.now(timezone.utc),
        )
        db.add(ann)
        db.commit()
        ann_id = ann.id
    finally:
        db.close()

    calls = {"count": 0}

    def fake_structured(contents, schema, **kwargs):
        calls["count"] += 1
        return (
            scanner.AnnouncementDeadlineBatch(
                deadlines=[
                    scanner.AnnouncementDeadlineItem(
                        announcement_id=ann_id,
                        title="Midterm Exam",
                        due_at_iso="2026-10-15T15:00:00-04:00",
                        description="Room H-937",
                        confidence=0.98,
                    )
                ]
            ),
            "gemini-3.5-flash-lite",
        )

    monkeypatch.setattr(scanner, "_call_gemini_structured", fake_structured)

    # First scan processes the announcement and queues a pending_confirmation deadline
    res1 = client.post("/api/v1/announcements/scan")
    assert res1.status_code == 200
    assert res1.json()["scanned_count"] == 1
    assert res1.json()["deadlines_found"] == 1
    assert calls["count"] == 1

    # Second scan is idempotent (0 unscanned announcements, 0 Gemini calls)
    res2 = client.post("/api/v1/announcements/scan")
    assert res2.status_code == 200
    assert res2.json()["scanned_count"] == 0
    assert calls["count"] == 1

    # Pending deadline appears in Confirmation Inbox and enters .ics once confirmed
    dash = client.get("/api/v1/dashboard").json()
    pending = [d for d in dash["pending_deadlines"] if d["source_type"] == "announcement_ai"]
    assert len(pending) == 1
    assert "Midterm Official Date" in (pending[0]["source_citation"] or "")

    assert "Midterm Exam" not in client.get("/api/v1/calendar/feed.ics").text
    assert client.patch(f"/api/v1/deadlines/{pending[0]['id']}", json={"status": "confirmed"}).status_code == 200
    assert "Midterm Exam" in client.get("/api/v1/calendar/feed.ics").text


def test_proactive_notifications_dedup_and_todays_focus(client: TestClient, monkeypatch):
    from app.domains.notifications import service as notif_svc

    sent_payloads: list[dict] = []

    def fake_send_discord(**kwargs):
        sent_payloads.append(kwargs)

    monkeypatch.setattr(notif_svc, "send_discord_embed", fake_send_discord)

    # Save Discord webhook settings (quiet hours disabled for deterministic test)
    put_res = client.put(
        "/api/v1/notifications/settings",
        json={
            "discord_webhook_url": "https://discord.com/api/webhooks/123/fake",
            "notify_new_assignments": True,
            "notify_new_announcements": True,
            "notify_deadline_24h": True,
            "notify_morning_brief": True,
            "auto_scan_announcements": True,
            "quiet_start_hour": 0,
            "quiet_end_hour": 0,
        },
    )
    assert put_res.status_code == 200

    # Test ping works
    assert client.post("/api/v1/notifications/test").status_code == 200
    assert len(sent_payloads) == 1

    # Add a deadline due in 10 hours -> shows in Today's Focus and triggers 1 deduplicated 24h alert
    course_id = client.get("/api/v1/courses").json()[0]["id"]
    due_10h = (datetime.now(timezone.utc) + timedelta(hours=10)).isoformat()
    assert (
        client.post(
            "/api/v1/deadlines",
            json={"course_id": course_id, "title": "Lab 4 Submission", "due_at": due_10h},
        ).status_code
        == 201
    )

    dash = client.get("/api/v1/dashboard").json()
    assert dash["todays_focus"] is not None
    assert any(i["title"] == "Lab 4 Submission" for i in dash["todays_focus"]["items"])

    override_gen = client.app.dependency_overrides[get_db]
    db = next(override_gen())
    try:
        assert notif_svc.check_and_send_deadline_reminders(db) == 1
        # Running again must NOT duplicate the alert
        assert notif_svc.check_and_send_deadline_reminders(db) == 0
    finally:
        db.close()

    logs = client.get("/api/v1/notifications/logs").json()
    assert len(logs) == 1
    assert logs[0]["status"] == "sent"


def test_weekly_class_schedule_and_recurring_ical(client: TestClient):
    created = client.post(
        "/api/v1/schedule/sessions",
        json={
            "course_code": "COMP 353",
            "section": "Y",
            "component": "Lecture",
            "day_of_week": 0,
            "start_time": "10:15",
            "end_time": "11:30",
            "location": "H-937",
            "term": "Winter 2027",
            "start_date": "2027-01-11",
            "end_date": "2027-04-12",
            "excluded_dates": ["2027-03-01", "2027-03-29"],
        },
    )
    assert created.status_code == 201
    sid = created.json()["id"]

    # Update room location
    patched = client.patch(f"/api/v1/schedule/sessions/{sid}", json={"location": "EV-1.605"})
    assert patched.status_code == 200
    assert patched.json()["location"] == "EV-1.605"

    # Recurring classes.ics export includes RRULE and holiday EXDATEs
    ics = client.get("/api/v1/calendar/classes.ics")
    assert ics.status_code == 200
    assert "COMP 353 Lecture (Y)" in ics.text
    assert "RRULE:FREQ=WEEKLY" in ics.text
    assert "EXDATE" in ics.text
    assert "EV-1.605" in ics.text

    assert client.delete(f"/api/v1/schedule/sessions/{sid}").status_code == 204
