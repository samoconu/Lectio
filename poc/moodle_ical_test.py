"""PoC 1: Fetch and inspect Concordia Moodle dynamic iCalendar (.ics) feed.

Usage:
    python poc/moodle_ical_test.py
"""

from __future__ import annotations

import os
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv
from icalendar import Calendar


def normalize_dt(prop) -> str:
    if prop is None:
        return "N/A"
    val = prop.dt
    if isinstance(val, datetime):
        if val.tzinfo is None:
            return val.isoformat()
        return val.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return str(val)


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    load_dotenv(root / ".env")

    url = os.getenv("MOODLE_CALENDAR_URL") or os.getenv("MOODLE_ICAL_URL")
    if not url:
        print("ERROR: MOODLE_CALENDAR_URL is not set in .env", file=sys.stderr)
        return 1

    print("Fetching Moodle iCalendar feed (URL redacted)...")
    try:
        with httpx.Client(timeout=20.0, follow_redirects=True) as client:
            resp = client.get(url)
    except httpx.HTTPError as exc:
        print(f"ERROR: HTTP request failed: {exc}", file=sys.stderr)
        return 1

    print(f"HTTP Status: {resp.status_code}")
    print(f"Content-Type: {resp.headers.get('content-type', 'unknown')}")
    print(f"Payload Size: {len(resp.content):,} bytes")

    if resp.status_code != 200:
        print("ERROR: Non-200 response from Moodle calendar endpoint.", file=sys.stderr)
        return 1

    try:
        cal = Calendar.from_ical(resp.content)
    except Exception as exc:
        print(f"ERROR: Failed to parse iCalendar payload: {exc}", file=sys.stderr)
        return 1

    print(f"Calendar PRODID: {cal.get('prodid', 'N/A')}")
    print(f"Calendar X-WR-CALNAME: {cal.get('x-wr-calname', 'N/A')}")

    events = [c for c in cal.walk() if c.name == "VEVENT"]
    print(f"\nTotal VEVENTs found: {len(events)}")

    if not events:
        print("No events in current feed window.")
        return 0

    field_counts: Counter[str] = Counter()
    categories_counts: Counter[str] = Counter()

    parsed_events = []
    for ev in events:
        for key in ev.keys():
            field_counts[str(key).upper()] += 1

        raw_cat = ev.get("categories")
        cats: list[str] = []
        if raw_cat is not None:
            if isinstance(raw_cat, list):
                for item in raw_cat:
                    cats.extend(str(c) for c in item.cats)
            else:
                cats.extend(str(c) for c in raw_cat.cats)
        for c in cats:
            categories_counts[c] += 1

        dtstart = ev.get("dtstart")
        sort_key = ""
        if dtstart is not None:
            val = dtstart.dt
            sort_key = val.isoformat() if hasattr(val, "isoformat") else str(val)

        parsed_events.append(
            {
                "sort_key": sort_key,
                "uid": str(ev.get("uid", "")),
                "summary": str(ev.get("summary", "")).strip(),
                "start": normalize_dt(dtstart),
                "end": normalize_dt(ev.get("dtend")),
                "categories": cats,
                "description": str(ev.get("description", "")).strip(),
                "last_modified": normalize_dt(ev.get("last-modified")),
                "class": str(ev.get("class", "")),
            }
        )

    print("\n--- Field Presence Across Events ---")
    for field, count in field_counts.most_common():
        print(f"  {field:18s}: {count}/{len(events)}")

    print("\n--- Categories (Courses / Groups) ---")
    if categories_counts:
        for cat, count in categories_counts.most_common():
            print(f"  {cat}: {count} event(s)")
    else:
        print("  (No CATEGORIES fields found)")

    parsed_events.sort(key=lambda e: e["sort_key"])
    sample_size = min(20, len(parsed_events))
    print(f"\n--- Sample Events (showing {sample_size} of {len(parsed_events)}, chronological) ---")
    for idx, ev in enumerate(parsed_events[:sample_size], start=1):
        cat_str = ", ".join(ev["categories"]) if ev["categories"] else "None"
        desc_preview = ev["description"].replace("\n", " ").strip()
        if len(desc_preview) > 120:
            desc_preview = desc_preview[:117] + "..."
        print(f"\n[{idx}] {ev['summary']}")
        print(f"    Start:       {ev['start']}  |  End: {ev['end']}")
        print(f"    Categories:  {cat_str}")
        print(f"    UID:         {ev['uid']}")
        print(f"    Last-Mod:    {ev['last_modified']}")
        if desc_preview:
            print(f"    Description: {desc_preview}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
