"""HTML (Jinja2) → PDF (WeasyPrint), shrinking until it fits on one A4 page."""

import logging
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML

log = logging.getLogger(__name__)
TEMPLATES = Path(__file__).parent / "templates"

WEEKDAYS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
          "agosto", "setembro", "outubro", "novembro", "dezembro"]


def long_date(d: date) -> str:
    return f"{WEEKDAYS[d.weekday()]}, {d.day} de {MONTHS[d.month - 1]} de {d.year}"


def short_day(d: date) -> str:
    return f"{WEEKDAYS[d.weekday()][:3]} {d.day}/{d.month:02d}"


def fmt_pct(v: float | None) -> str:
    if v is None:
        return ""
    arrow = "▲" if v > 0.005 else "▼" if v < -0.005 else "■"
    return f"{arrow} {abs(v):.2f}%".replace(".", ",")


def _env() -> Environment:
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html", "j2"]))
    env.filters["pct"] = fmt_pct
    env.filters["short_day"] = lambda s: short_day(date.fromisoformat(s))
    return env


def render_pdf(ctx: dict, out_pdf: Path) -> int:
    """Renders to out_pdf; returns the number of pages (1 unless content is truly too long)."""
    template = _env().get_template("journal.html.j2")
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    news_key = "news"
    while True:
        for density in range(4):
            html = template.render(**ctx, density=density)
            doc = HTML(string=html, base_url=str(TEMPLATES)).render()
            if len(doc.pages) == 1:
                break
        if len(doc.pages) == 1 or not ctx.get(news_key) or len(ctx[news_key]) <= 2:
            break
        log.info("page overflow at max density; dropping one news item")
        ctx = {**ctx, news_key: ctx[news_key][:-1]}
    out_pdf.with_suffix(".html").write_text(html)
    doc.write_pdf(out_pdf)
    log.info("rendered %s (density %d, %d page(s))", out_pdf, density, len(doc.pages))
    return len(doc.pages)
