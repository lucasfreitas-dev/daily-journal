"""O Matinal — build today's edition, render to PDF and (optionally) print it.

    matinal                      # today's edition → data/out/YYYY-MM-DD.pdf
    matinal --print              # ...and send it to PRINTER_QUEUE
    matinal --date 2026-12-12    # a specific day (edition kind follows the weekday)
    matinal --edition sunday     # force daily | saturday | sunday
    matinal --no-ai              # skip Claude, print raw data
"""

import argparse
import logging
import sys
from datetime import date, datetime, timedelta

from . import ai
from .config import load_config
from .printer import print_pdf
from .render import long_date, render_pdf, short_day
from .sources.calendar import fetch_events
from .sources.history import fetch_history
from .sources.markets import fetch_markets
from .sources.news import fetch_news
from .sources.weather import fetch_weather
from .store import Store

log = logging.getLogger("matinal")

EDITION_LABELS = {
    "daily": "Edição diária",
    "saturday": "Edição de sábado",
    "sunday": "Edição de domingo",
}


def edition_kind(day: date) -> str:
    return {5: "saturday", 6: "sunday"}.get(day.weekday(), "daily")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="matinal", description="Build and print O Matinal")
    p.add_argument("--date", type=date.fromisoformat, help="YYYY-MM-DD (default: today)")
    p.add_argument("--edition", choices=["auto", "daily", "saturday", "sunday"], default="auto")
    p.add_argument("--no-ai", action="store_true", help="skip Claude; use raw data")
    p.add_argument("--print", dest="do_print", action="store_true", help="send to PRINTER_QUEUE")
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = load_config()
    now = datetime.now(cfg.tz)
    day = args.date or now.date()
    kind = edition_kind(day) if args.edition == "auto" else args.edition
    store = Store(cfg.data_dir / "matinal.db")
    missing: list[str] = []

    def attempt(label, fn):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 — "print what works"
            log.warning("%s unavailable: %s", label, e)
            missing.append(label)
            return None

    log.info("building %s edition for %s", kind, day)

    # --- Fetch -------------------------------------------------------------
    agenda = week_events = None
    if cfg.ical_urls:
        span = 8 if kind == "sunday" else 1
        events = attempt("Agenda", lambda: fetch_events(cfg.ical_urls, day, day + timedelta(days=span), cfg.tz))
        if events is not None:
            agenda = [e for e in events if e["date"] == day.isoformat()]
            week_events = [e for e in events if e["date"] > day.isoformat()]
    else:
        log.info("ICAL_URL not set; skipping agenda")

    weather = attempt("Tempo", lambda: fetch_weather(cfg.latitude, cfg.longitude, cfg.tz.key, day))
    markets = attempt("Mercados", fetch_markets)
    headlines = attempt("Notícias", lambda: fetch_news(cfg.feeds, cfg.max_per_feed, cfg.max_age_hours)) or []
    history = attempt("Hoje na história", lambda: fetch_history(day))
    week_picks = store.picks_between(day - timedelta(days=6), day) if kind == "saturday" else []

    # --- Editorial (Claude) ------------------------------------------------
    today_long = long_date(day)
    prompt_ctx = {
        "reader": cfg.reader_name,
        "city": cfg.location_name,
        "today_long": today_long,
        "edition_label": EDITION_LABELS[kind],
    }
    data = {
        "agenda_hoje": agenda,
        "tempo": weather and {k: v for k, v in weather.items() if k != "week"},
        "mercados": markets and [
            {"label": m["label"], "valor": m["value_fmt"], "day_pct": round(m["day_pct"], 2),
             "week_pct": None if m.get("week_pct") is None else round(m["week_pct"], 2)}
            for m in markets
        ],
        "headlines": [{k: h[k] for k in ("id", "section", "source", "title", "summary")} for h in headlines],
        "history": history,
    }
    if kind == "saturday":
        data["week_picks"] = week_picks
    if kind == "sunday":
        data["week_events"] = week_events
        data["week_weather"] = weather and weather["week"]

    content = None
    if not args.no_ai:
        content = attempt("Resumos (Claude)", lambda: ai.run_claude(
            ai.build_prompt(kind, prompt_ctx, data), ai.schema_for(kind),
            cfg.claude_model, cfg.claude_timeout, cfg.claude_token,
        ))
    if content is None:
        content = ai.fallback(kind, data)

    # Attach source names to the chosen headlines.
    by_id = {h["id"]: h for h in headlines}
    news = []
    for n in content.get("news") or []:
        src = by_id.get(n.get("id"), {})
        news.append({**n, "source": src.get("source"), "link": src.get("link")})

    week_days = None
    if kind == "sunday" and week_events is not None:
        week_days = []
        for i in range(1, 8):
            d = day + timedelta(days=i)
            week_days.append({
                "label": short_day(d),
                "events": [e for e in week_events if e["date"] == d.isoformat()],
            })

    # --- Render ------------------------------------------------------------
    ctx = {
        "kind": kind,
        "edition_no": store.edition_number(day),
        "edition_label": EDITION_LABELS[kind],
        "today_long": today_long[0].upper() + today_long[1:],
        "city": cfg.location_name,
        "briefing": content.get("briefing"),
        "agenda": agenda,
        "weather": weather,
        "markets": markets,
        "news": news,
        "history": content.get("history"),
        "quote": content.get("quote"),
        "week_review": content.get("week_review"),
        "week_ahead": content.get("week_ahead"),
        "week_days": week_days,
        "generated_at": now.strftime("%H:%M"),
        "missing": missing,
    }
    pdf = cfg.data_dir / "out" / f"{day.isoformat()}.pdf"
    render_pdf(ctx, pdf)
    store.save_edition(day, kind, news or (content.get("week_review") or {}).get("stories", []))
    print(pdf)

    if args.do_print:
        if not cfg.printer_queue:
            log.error("--print given but PRINTER_QUEUE is empty")
            return 1
        print_pdf(pdf, cfg.printer_queue, f"O Matinal {day.isoformat()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
