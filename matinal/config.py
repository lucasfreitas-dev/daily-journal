"""Loads config.toml (non-secret settings) and .env (secrets)."""

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Feed:
    section: str
    name: str
    url: str


@dataclass
class Config:
    reader_name: str
    location_name: str
    latitude: float
    longitude: float
    tz: ZoneInfo
    claude_model: str
    claude_timeout: int
    feeds: list[Feed]
    max_per_feed: int
    max_age_hours: int
    ical_urls: list[str] = field(default_factory=list)
    claude_token: str | None = None
    printer_queue: str | None = None
    data_dir: Path = ROOT / "data"


def load_config(path: Path | None = None) -> Config:
    load_dotenv(ROOT / ".env")
    raw = tomllib.loads((path or ROOT / "config.toml").read_text())
    loc, news = raw["location"], raw["news"]
    return Config(
        reader_name=raw["reader"]["name"],
        location_name=loc["name"],
        latitude=loc["latitude"],
        longitude=loc["longitude"],
        tz=ZoneInfo(loc["timezone"]),
        claude_model=raw["claude"]["model"],
        claude_timeout=raw["claude"]["timeout_seconds"],
        feeds=[Feed(**f) for f in news["feeds"]],
        max_per_feed=news["max_per_feed"],
        max_age_hours=news["max_age_hours"],
        ical_urls=os.getenv("ICAL_URL", "").split(),
        claude_token=os.getenv("CLAUDE_CODE_OAUTH_TOKEN") or None,
        printer_queue=os.getenv("PRINTER_QUEUE") or None,
        data_dir=Path(os.getenv("MATINAL_DATA_DIR", ROOT / "data")),
    )
