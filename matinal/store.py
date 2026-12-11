"""SQLite store: edition numbers and daily news picks (feeds the Saturday week-in-review)."""

import sqlite3
from datetime import date
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS editions (
    date TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS picks (
    date TEXT NOT NULL,
    section TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT,
    link TEXT
);
CREATE INDEX IF NOT EXISTS picks_date ON picks(date);
"""


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def edition_number(self, day: date) -> int:
        """1-based count of editions up to and including `day` (stable on re-runs)."""
        row = self.db.execute("SELECT COUNT(*) FROM editions WHERE date < ?", (day.isoformat(),)).fetchone()
        return row[0] + 1

    def save_edition(self, day: date, kind: str, picks: list[dict]) -> None:
        d = day.isoformat()
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO editions(date, kind) VALUES (?, ?)", (d, kind))
            self.db.execute("DELETE FROM picks WHERE date = ?", (d,))
            self.db.executemany(
                "INSERT INTO picks(date, section, title, summary, link) VALUES (?, ?, ?, ?, ?)",
                [(d, p["section"], p["title"], p.get("summary"), p.get("link")) for p in picks],
            )

    def picks_between(self, start: date, end: date) -> list[dict]:
        """Picks with date in [start, end)."""
        rows = self.db.execute(
            "SELECT date, section, title, summary FROM picks WHERE date >= ? AND date < ? ORDER BY date",
            (start.isoformat(), end.isoformat()),
        ).fetchall()
        return [dict(r) for r in rows]
