from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from icalendar import Calendar, Event

from app.models import ClassSession


def _parse_hhmm(raw: str) -> time:
    h, m = raw.strip().split(":", 1)
    return time(int(h), int(m))


def _first_weekday_on_or_after(start: date, target_dow: int) -> date:
    delta = (target_dow - start.weekday()) % 7
    return start + timedelta(days=delta)


def build_classes_ical_feed(sessions: list[ClassSession]) -> bytes:
    """Export recurring weekly class blocks as an RFC 5545 .ics calendar with holiday EXDATEs."""
    cal = Calendar()
    cal.add("prodid", "-//Lectio Class Schedule//Concordia//EN")
    cal.add("version", "2.0")
    cal.add("x-wr-calname", "Lectio Class Schedule")

    for s in sessions:
        if s.day_of_week is None or not s.start_time or not s.end_time:
            continue  # Skip asynchronous online courses from timed blocks

        try:
            tz = ZoneInfo(s.timezone or "America/Toronto")
        except Exception:
            tz = timezone.utc

        start_d = date.fromisoformat(s.start_date)
        end_d = date.fromisoformat(s.end_date)
        first_day = _first_weekday_on_or_after(start_d, s.day_of_week)
        if first_day > end_d:
            continue

        st = _parse_hhmm(s.start_time)
        et = _parse_hhmm(s.end_time)
        dtstart = datetime.combine(first_day, st, tzinfo=tz)
        dtend = datetime.combine(first_day, et, tzinfo=tz)
        until_utc = datetime(end_d.year, end_d.month, end_d.day, 23, 59, 59, tzinfo=tz).astimezone(timezone.utc)

        ev = Event()
        ev.add("uid", f"lectio-class-{s.id}@lectio.local")
        sec = f" ({s.section})" if s.section else ""
        ev.add("summary", f"{s.course_code} {s.component}{sec}")
        ev.add("dtstart", dtstart)
        ev.add("dtend", dtend)
        ev.add("rrule", {"freq": "weekly", "until": until_utc})

        if s.location:
            ev.add("location", s.location)

        desc_parts = [f"Term: {s.term}", f"Component: {s.component}"]
        if s.course_title:
            desc_parts.insert(0, s.course_title)
        ev.add("description", " · ".join(desc_parts))

        if s.excluded_dates_json:
            try:
                ex_list = json.loads(s.excluded_dates_json)
            except Exception:
                ex_list = []
            ex_dts = []
            for raw_d in ex_list:
                try:
                    ex_d = date.fromisoformat(str(raw_d))
                except ValueError:
                    continue
                if ex_d.weekday() == s.day_of_week and start_d <= ex_d <= end_d:
                    ex_dts.append(datetime.combine(ex_d, st, tzinfo=tz))
            if ex_dts:
                ev.add("exdate", ex_dts)

        cal.add_component(ev)

    return cal.to_ical()
