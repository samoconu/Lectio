from __future__ import annotations

import html
import re
from datetime import datetime, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.storage import LocalFileStorage
from app.domains.ingestion.base import SyncSummary
from app.models import Announcement, Course, Deadline, Material

TERM_PATTERN = re.compile(r"\((Fall|Winter|Summer)\s+\d{4}\)", re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")


def strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    text = TAG_RE.sub(" ", raw)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def infer_term(fullname: str) -> str | None:
    m = TERM_PATTERN.search(fullname or "")
    return m.group(0).strip("()") if m else None


def infer_doc_type(filename: str, section_name: str | None = None) -> str:
    haystack = f"{filename} {section_name or ''}".lower()
    if any(k in haystack for k in ("outline", "syllabus")):
        return "syllabus"
    if any(k in haystack for k in ("assign", "homework", "hw", "lab", "project")):
        return "assignment"
    if any(k in haystack for k in ("tutorial", "tut", "exercise")):
        return "tutorial"
    if any(k in haystack for k in ("lecture", "slide", "week", "chap", "notes")):
        return "lecture"
    return "unclassified"


def matches_muted_patterns(text: str, muted_patterns: str | None) -> bool:
    if not muted_patterns:
        return False
    lowered = text.lower()
    for pat in (p.strip().lower() for p in muted_patterns.splitlines() if p.strip()):
        if pat in lowered:
            return True
    return False


class MoodleRestConnector:
    """Official Moodle Mobile Web Services REST connector."""

    name = "moodle_rest"

    def __init__(
        self,
        base_url: str,
        token: str,
        storage: LocalFileStorage,
        download_files: bool = False,
        max_download_bytes: int = 15 * 1024 * 1024,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.storage = storage
        self.download_files = download_files
        self.max_download_bytes = max_download_bytes

    def _call(self, client: httpx.Client, wsfunction: str, extra: dict | None = None):
        params = {
            "wstoken": self.token,
            "wsfunction": wsfunction,
            "moodlewsrestformat": "json",
        }
        if extra:
            params.update(extra)
        resp = client.get(f"{self.base_url}/webservice/rest/server.php", params=params)
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, dict) and "exception" in data:
            raise RuntimeError(f"Moodle {wsfunction}: {data.get('errorcode')} - {data.get('message')}")
        return data

    def download_material_bytes(self, source_url: str) -> bytes:
        sep = "&" if "?" in source_url else "?"
        with httpx.Client(timeout=30.0, follow_redirects=True) as client:
            resp = client.get(f"{source_url}{sep}token={self.token}")
            resp.raise_for_status()
            return resp.content

    def sync(self, db: Session) -> SyncSummary:
        if not self.token:
            raise RuntimeError("MOODLE_TOKEN is not configured")

        summary = SyncSummary()
        with httpx.Client(timeout=25.0, follow_redirects=True) as client:
            site_info = self._call(client, "core_webservice_get_site_info")
            userid = site_info["userid"]

            raw_courses = self._call(client, "core_enrol_get_users_courses", {"userid": userid})
            course_by_moodle_id: dict[int, Course] = {}

            for rc in raw_courses:
                moodle_id = int(rc["id"])
                course = db.scalar(select(Course).where(Course.moodle_id == moodle_id))
                if course is None:
                    course = Course(
                        moodle_id=moodle_id,
                        shortname=rc.get("shortname") or f"COURSE-{moodle_id}",
                        fullname=rc.get("fullname") or rc.get("shortname") or f"Course {moodle_id}",
                        term=infer_term(rc.get("fullname", "")),
                    )
                    db.add(course)
                    db.flush()
                else:
                    course.shortname = rc.get("shortname") or course.shortname
                    course.fullname = rc.get("fullname") or course.fullname
                    course.term = infer_term(course.fullname) or course.term

                course_by_moodle_id[moodle_id] = course
                summary.courses_synced += 1

            # Sync course contents (files) & announcements for each active course
            for moodle_id, course in course_by_moodle_id.items():
                if not course.is_active:
                    continue

                summary.materials_synced += self._sync_course_materials(client, db, course, moodle_id, summary)
                summary.announcements_synced += self._sync_course_announcements(
                    client, db, course, moodle_id, summary
                )

            # Sync assignments across all courses
            if course_by_moodle_id:
                params = {f"courseids[{i}]": cid for i, cid in enumerate(course_by_moodle_id.keys())}
                assigns_payload = self._call(client, "mod_assign_get_assignments", params)
                for c_entry in assigns_payload.get("courses", []):
                    course = course_by_moodle_id.get(int(c_entry["id"]))
                    if not course or not course.is_active:
                        continue
                    for a in c_entry.get("assignments", []):
                        due_ts = int(a.get("duedate") or 0)
                        if due_ts <= 0:
                            continue
                        due_at = datetime.fromtimestamp(due_ts, tz=timezone.utc)
                        uid = f"moodle-assign-{a['id']}"
                        title = a.get("name") or "Untitled Assignment"
                        was_new = self._upsert_deadline(
                            db=db,
                            course=course,
                            external_uid=uid,
                            title=title,
                            description=strip_html(a.get("intro")),
                            due_at=due_at,
                            source_type="moodle_assign",
                            source_url=f"{self.base_url}/mod/assign/view.php?id={a.get('cmid')}"
                            if a.get("cmid")
                            else None,
                        )
                        if was_new:
                            summary.new_assignment_titles.append(f"[{course.shortname}] {title}")
                        summary.deadlines_synced += 1

            # Sync upcoming action events (quizzes, lab reports, etc.)
            cal_payload = self._call(
                client,
                "core_calendar_get_action_events_by_timesort",
                {"limitnum": 50},
            )
            for ev in cal_payload.get("events", []):
                ts = int(ev.get("timesort") or ev.get("timestart") or 0)
                if ts <= 0:
                    continue
                ev_course_id = ev.get("course", {}).get("id")
                course = course_by_moodle_id.get(int(ev_course_id)) if ev_course_id else None
                if course and not course.is_active:
                    continue
                uid = f"moodle-cal-{ev['id']}"
                self._upsert_deadline(
                    db=db,
                    course=course,
                    external_uid=uid,
                    title=ev.get("name") or "Calendar Event",
                    description=strip_html(ev.get("description")),
                    due_at=datetime.fromtimestamp(ts, tz=timezone.utc),
                    source_type="moodle_calendar",
                    source_url=ev.get("url"),
                )
                summary.deadlines_synced += 1

            db.commit()
        return summary

    def _sync_course_materials(
        self, client: httpx.Client, db: Session, course: Course, moodle_id: int, summary: SyncSummary
    ) -> int:
        count = 0
        sections = self._call(client, "core_course_get_contents", {"courseid": moodle_id})
        for section in sections:
            section_name = (section.get("name") or "").strip() or None
            for mod in section.get("modules", []):
                mod_id = int(mod["id"])
                mod_title = (mod.get("name") or "").strip()
                for item in mod.get("contents", []):
                    if item.get("type") != "file" or not item.get("fileurl"):
                        continue
                    filename = item.get("filename") or mod_title or f"file_{mod_id}"
                    file_size = int(item.get("filesize") or 0) or None
                    timemodified = int(item.get("timemodified") or 0)
                    remote_mod_at = (
                        datetime.fromtimestamp(timemodified, tz=timezone.utc) if timemodified > 0 else None
                    )

                    mat = db.scalar(
                        select(Material).where(
                            Material.course_id == course.id,
                            Material.moodle_module_id == mod_id,
                            Material.filename == filename,
                        )
                    )
                    needs_download = False
                    if mat is None:
                        inferred = infer_doc_type(filename, section_name)
                        mat = Material(
                            course_id=course.id,
                            moodle_module_id=mod_id,
                            section_name=section_name,
                            title=mod_title or filename,
                            filename=filename,
                            mime_type=item.get("mimetype"),
                            file_size=file_size,
                            source_url=item["fileurl"],
                            doc_type=inferred,
                            remote_modified_at=remote_mod_at,
                        )
                        db.add(mat)
                        needs_download = True
                        if inferred == "assignment":
                            summary.new_assignment_titles.append(f"[{course.shortname}] {filename}")
                    else:
                        if remote_mod_at and mat.remote_modified_at != remote_mod_at:
                            needs_download = True
                        mat.section_name = section_name
                        mat.title = mod_title or filename
                        mat.mime_type = item.get("mimetype") or mat.mime_type
                        mat.file_size = file_size or mat.file_size
                        mat.source_url = item["fileurl"]
                        mat.remote_modified_at = remote_mod_at

                    if (
                        self.download_files
                        and needs_download
                        and (file_size is None or file_size <= self.max_download_bytes)
                    ):
                        sep = "&" if "?" in item["fileurl"] else "?"
                        resp = client.get(f"{item['fileurl']}{sep}token={self.token}")
                        if resp.status_code == 200:
                            key = self.storage.safe_key(course.shortname, filename)
                            saved_key, sha = self.storage.save_bytes(key, resp.content)
                            mat.storage_key = saved_key
                            mat.content_sha256 = sha
                    count += 1
        return count

    def _sync_course_announcements(
        self, client: httpx.Client, db: Session, course: Course, moodle_id: int, summary: SyncSummary
    ) -> int:
        count = 0
        forums = self._call(client, "mod_forum_get_forums_by_courses", {"courseids[0]": moodle_id})
        news_forums = [f for f in forums if f.get("type") == "news"]
        for forum in news_forums:
            disc_payload = self._call(
                client,
                "mod_forum_get_forum_discussions",
                {"forumid": forum["id"], "perpage": 15},
            )
            for d in disc_payload.get("discussions", []):
                disc_id = int(d["discussion"])
                existing = db.scalar(
                    select(Announcement).where(Announcement.moodle_discussion_id == disc_id)
                )
                posted_ts = int(d.get("created") or d.get("timemodified") or 0)
                posted_at = (
                    datetime.fromtimestamp(posted_ts, tz=timezone.utc)
                    if posted_ts > 0
                    else datetime.now(timezone.utc)
                )
                title = d.get("name") or d.get("subject") or "Announcement"
                if existing is None:
                    db.add(
                        Announcement(
                            course_id=course.id,
                            moodle_discussion_id=disc_id,
                            title=title,
                            body_text=strip_html(d.get("message")),
                            author=d.get("userfullname"),
                            source_url=f"{self.base_url}/mod/forum/discuss.php?d={disc_id}",
                            posted_at=posted_at,
                        )
                    )
                    summary.new_announcement_titles.append(f"[{course.shortname}] {title}")
                else:
                    existing.title = d.get("name") or existing.title
                    existing.body_text = strip_html(d.get("message")) or existing.body_text
                count += 1
        return count

    def _upsert_deadline(
        self,
        db: Session,
        course: Course | None,
        external_uid: str,
        title: str,
        description: str | None,
        due_at: datetime,
        source_type: str,
        source_url: str | None,
    ) -> bool:
        existing = db.scalar(select(Deadline).where(Deadline.external_uid == external_uid))
        auto_muted = matches_muted_patterns(title, course.muted_patterns) if course else False
        if existing is None:
            db.add(
                Deadline(
                    course_id=course.id if course else None,
                    external_uid=external_uid,
                    title=title,
                    description=description or None,
                    due_at=due_at,
                    source_type=source_type,
                    source_url=source_url,
                    status="confirmed",
                    is_muted=auto_muted,
                )
            )
            return True
        existing.title = title
        existing.description = description or existing.description
        existing.due_at = due_at
        existing.source_url = source_url or existing.source_url
        if auto_muted:
            existing.is_muted = True
        return False
