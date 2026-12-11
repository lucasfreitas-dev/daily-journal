"""Google Calendar via secret iCal URL(s)."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import icalendar
import recurring_ical_events

from . import client


def _clean_location(loc: str) -> str | None:
    loc = loc.strip()
    if not loc or loc.startswith("http"):
        return None
    return loc if len(loc) <= 45 else loc[:44] + "…"


def fetch_events(urls: list[str], start: date, end: date, tz: ZoneInfo) -> list[dict]:
    """Events with start in [start, end). Returns dicts sorted by day, all-day first, then time."""
    events = []
    with client() as http:
        for url in urls:
            resp = http.get(url)
            resp.raise_for_status()
            cal = icalendar.Calendar.from_ical(resp.content)
            for ev in recurring_ical_events.of(cal).between(start, end):
                if str(ev.get("STATUS", "")).upper() == "CANCELLED":
                    continue
                dtstart = ev.decoded("DTSTART")
                dtend = ev.decoded("DTEND") if "DTEND" in ev else None
                all_day = not isinstance(dtstart, datetime)
                if not all_day:
                    dtstart = (dtstart if dtstart.tzinfo else dtstart.replace(tzinfo=tz)).astimezone(tz)
                    if isinstance(dtend, datetime):
                        dtend = (dtend if dtend.tzinfo else dtend.replace(tzinfo=tz)).astimezone(tz)
                    else:
                        dtend = None
                day = dtstart if all_day else dtstart.date()
                events.append({
                    "title": str(ev.get("SUMMARY", "(sem título)")).strip(),
                    "date": day.isoformat(),
                    "all_day": all_day,
                    "start": None if all_day else dtstart.strftime("%H:%M"),
                    "end": dtend.strftime("%H:%M") if dtend else None,
                    "location": _clean_location(str(ev.get("LOCATION", ""))),
                })
    events.sort(key=lambda e: (e["date"], not e["all_day"], e["start"] or ""))
    return events
