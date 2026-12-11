"""Headlines from RSS feeds."""

import html
import logging
import re
import time
from calendar import timegm

import feedparser

from ..config import Feed
from . import client

log = logging.getLogger(__name__)
TAG_RE = re.compile(r"<[^>]+>")


# Feed boilerplate that isn't a real summary.
JUNK_RES = [
    re.compile(r"Article URL:.*", re.S),                     # Hacker News (hnrss)
    re.compile(r"The post .* appeared first on .*", re.S),   # WordPress feeds (InfoMoney)
    re.compile(r"Continue reading.*", re.S),
]


def _clean(text: str, limit: int) -> str:
    text = html.unescape(TAG_RE.sub(" ", text or ""))
    for junk in JUNK_RES:
        text = junk.sub("", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"


def fetch_news(feeds: list[Feed], max_per_feed: int, max_age_hours: int) -> list[dict]:
    """Returns headlines with a stable integer id. Feeds that fail are skipped (logged)."""
    cutoff = time.time() - max_age_hours * 3600
    items: list[dict] = []
    failures = 0
    with client() as http:
        for feed in feeds:
            try:
                resp = http.get(feed.url)
                resp.raise_for_status()
                parsed = feedparser.parse(resp.content)
            except Exception as e:  # noqa: BLE001
                failures += 1
                log.warning("feed %s failed: %s", feed.name, e)
                continue
            count = 0
            for entry in parsed.entries:
                ts = entry.get("published_parsed") or entry.get("updated_parsed")
                epoch = timegm(ts) if ts else None
                if epoch and epoch < cutoff:
                    continue
                items.append({
                    "id": len(items) + 1,
                    "section": feed.section,
                    "source": feed.name,
                    "title": _clean(entry.get("title", ""), 200),
                    "summary": _clean(entry.get("summary", ""), 280),
                    "link": entry.get("link"),
                    "published": epoch,
                })
                count += 1
                if count >= max_per_feed:
                    break
    if not items:
        raise RuntimeError(f"no headlines ({failures} feeds failed)")
    return items
