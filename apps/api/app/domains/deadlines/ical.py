from __future__ import annotations

from datetime import timedelta

from icalendar import Calendar, Event

from app.models import Deadline


def build_ical_feed(deadlines: list[Deadline]) -> bytes:
    cal = Calendar()
    cal.add("prodid", "-//Lectio Academic Assistant//Concordia//EN")
    cal.add("version", "2.0")
    cal.add("x-wr-calname", "Lectio Academic Deadlines")

    for d in deadlines:
        if d.status != "confirmed" or d.is_muted:
            continue
        ev = Event()
        ev.add("uid", d.external_uid or f"lectio-deadline-{d.id}@lectio.local")
        prefix = f"[{d.course.shortname}] " if d.course else ""
        ev.add("summary", f"{prefix}{d.title}")
        ev.add("dtstart", d.due_at)
        ev.add("dtend", d.due_at + timedelta(hours=1))
        if d.description:
            ev.add("description", d.description)
        if d.source_url:
            ev.add("url", d.source_url)
        cal.add_component(ev)

    return cal.to_ical()
