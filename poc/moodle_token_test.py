"""PoC 2: Verify Concordia Moodle Mobile Web Services REST API access.

Usage:
    1. Set MOODLE_TOKEN in .env (keep secret!)
    2. Run: python poc/moodle_token_test.py
"""

from __future__ import annotations

import base64
import os
import re
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv


def extract_token(raw: str) -> str:
    """Accept either a raw 32-char Moodle token or the base64 moodlemobile:// payload."""
    val = raw.strip()
    if val.startswith("moodlemobile://token="):
        val = val.split("moodlemobile://token=", 1)[1]
    if re.fullmatch(r"[0-9a-fA-F]{32}", val):
        return val
    # Try base64 decoding (pad if needed)
    try:
        padded = val + "=" * (-len(val) % 4)
        decoded = base64.b64decode(padded).decode("utf-8", errors="ignore")
        parts = decoded.split(":::")
        if len(parts) >= 2 and re.fullmatch(r"[0-9a-fA-F]{32}", parts[1].strip()):
            print("Note: Auto-decoded base64 moodlemobile token payload in memory.")
            return parts[1].strip()
    except Exception:
        pass
    return val


def call_moodle(client: httpx.Client, base_url: str, token: str, wsfunction: str, extra: dict | None = None):
    params = {
        "wstoken": token,
        "wsfunction": wsfunction,
        "moodlewsrestformat": "json",
    }
    if extra:
        params.update(extra)
    resp = client.get(f"{base_url.rstrip('/')}/webservice/rest/server.php", params=params)
    if resp.status_code != 200:
        raise RuntimeError(
            f"{wsfunction} returned HTTP {resp.status_code} "
            f"(waf={resp.headers.get('x-amzn-waf-action')})"
        )
    data = resp.json()
    if isinstance(data, dict) and "exception" in data:
        raise RuntimeError(f"{wsfunction} error: {data.get('errorcode')} - {data.get('message')}")
    return data


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    load_dotenv(root / ".env")

    base_url = os.getenv("MOODLE_BASE_URL", "https://moodle.concordia.ca/moodle")
    raw_token = os.getenv("MOODLE_TOKEN")
    if not raw_token:
        print("ERROR: MOODLE_TOKEN is not set in .env", file=sys.stderr)
        return 1
    token = extract_token(raw_token)

    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        print("1) Calling core_webservice_get_site_info...")
        site = call_moodle(client, base_url, token, "core_webservice_get_site_info")
        userid = site.get("userid")
        print(f"   OK! Site: {site.get('sitename')} | Moodle: {site.get('release')} | UserID: {userid}")

        print("\n2) Calling core_enrol_get_users_courses...")
        courses = call_moodle(client, base_url, token, "core_enrol_get_users_courses", {"userid": userid})
        print(f"   OK! Found {len(courses)} enrolled course(s).")
        for c in courses[:10]:
            print(f"   - [{c.get('id')}] {c.get('shortname')}: {c.get('fullname')}")

        if courses:
            sample_course_id = courses[0]["id"]
            print(f"\n3) Calling core_course_get_contents for course {sample_course_id}...")
            sections = call_moodle(
                client, base_url, token, "core_course_get_contents", {"courseid": sample_course_id}
            )
            mod_count = sum(len(s.get("modules", [])) for s in sections)
            print(f"   OK! {len(sections)} section(s), {mod_count} module(s).")

            print("\n4) Calling mod_assign_get_assignments...")
            assigns = call_moodle(
                client, base_url, token, "mod_assign_get_assignments", {"courseids[0]": sample_course_id}
            )
            course_assigns = assigns.get("courses", [{}])[0].get("assignments", [])
            print(f"   OK! {len(course_assigns)} assignment(s) in sample course.")

        print("\n5) Calling core_calendar_get_action_events_by_timesort...")
        cal = call_moodle(
            client, base_url, token, "core_calendar_get_action_events_by_timesort", {"limitnum": 10}
        )
        events = cal.get("events", [])
        print(f"   OK! {len(events)} upcoming action event(s).")
        for ev in events[:5]:
            print(f"   - {ev.get('name')} (course={ev.get('course', {}).get('shortname', 'N/A')})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
