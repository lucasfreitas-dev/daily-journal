"""'Today in history' candidates from Wikipedia's On This Day feed."""

from datetime import date

from . import client


def fetch_history(day: date, limit: int = 15) -> list[dict]:
    with client() as http:
        for lang in ("pt", "en"):
            resp = http.get(
                f"https://{lang}.wikipedia.org/api/rest_v1/feed/onthisday/selected/{day.month:02d}/{day.day:02d}"
            )
            if resp.status_code != 200:
                continue
            items = resp.json().get("selected", [])
            if items:
                return [{"year": i.get("year"), "text": i["text"], "lang": lang} for i in items[:limit]]
    raise RuntimeError("no 'on this day' entries")
