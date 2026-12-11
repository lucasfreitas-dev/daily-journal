"""Editorial layer: one headless `claude -p` call per edition (Claude subscription), plus a no-AI fallback."""

import json
import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

log = logging.getLogger(__name__)

SECTIONS = ["Tech", "Mundo", "Finanças"]

_story = {
    "type": "object",
    "properties": {
        "section": {"type": "string", "enum": SECTIONS},
        "title": {"type": "string"},
        "summary": {"type": "string"},
    },
    "required": ["section", "title", "summary"],
}
_news_item = {
    "type": "object",
    "properties": {"id": {"type": "integer"}, **_story["properties"]},
    "required": ["id", *_story["required"]],
}

BASE_PROPERTIES = {
    "briefing": {"type": "string"},
    "history": {
        "type": "object",
        "properties": {"year": {"type": "integer"}, "text": {"type": "string"}},
        "required": ["year", "text"],
    },
    "quote": {
        "type": "object",
        "properties": {"text": {"type": "string"}, "author": {"type": "string"}},
        "required": ["text", "author"],
    },
}

NEWS_COUNT = {"daily": 6, "saturday": 0, "sunday": 4}

GUIDE = """\
Você é o editor de "O Matinal", um jornal pessoal de UMA página A4, impresso todo dia às 06:30 \
para {reader}, que mora em {city}. Escreva tudo em português do Brasil, num tom de jornal: claro, \
caloroso, direto e sem clichês. Use SOMENTE os fatos presentes nos dados abaixo — nunca invente \
compromissos, números, datas ou notícias. O espaço é muito limitado: respeite os limites de palavras.

Hoje é {today_long}. Edição: {edition_label}.

Tarefas:
- "briefing": um parágrafo de no máximo 70 palavras que começa com "Bom dia, {reader}!" e amarra o dia: \
os compromissos que mais importam (com horário), um conselho prático sobre o tempo (guarda-chuva se a chance \
de chuva for alta, protetor solar se o UV for alto), um movimento de mercado só se for relevante (>1%) e o \
assunto mais importante do noticiário.{briefing_extra}
- "history": escolha o fato mais interessante entre os candidatos de "hoje na história" e reescreva em no \
máximo 35 palavras, em português.
- "quote": uma citação real e conhecida (nada de citações apócrifas), traduzida para o português se preciso, \
com no máximo 25 palavras, idealmente conectada ao espírito do dia.{tasks_extra}

Responda apenas com o JSON pedido.
"""

NEWS_TASK = """
- "news": escolha as {n} manchetes mais relevantes entre "headlines" (use o "id" original), equilibrando as \
seções Tech, Mundo e Finanças. Evite duplicatas, esportes, celebridades e caça-cliques. "title": até 12 \
palavras, em português. "summary": até 30 palavras, em português, explicando por que importa."""

SATURDAY_TASK = """
- "week_review": a semana em revista. "stories": as 5 histórias mais importantes da semana (a partir de \
"week_picks" e "headlines"), cada uma com "title" (até 12 palavras) e "summary" (até 35 palavras). \
"markets": um parágrafo de até 45 palavras sobre como os mercados fecharam a semana (use "week_pct")."""

SUNDAY_TASK = """
- "week_ahead": "intro": até 50 palavras apresentando a semana que vem de {reader}, usando "week_events" \
(agenda da semana) e "week_weather". "highlights": até 4 frases curtas (até 15 palavras cada) com o que \
merece atenção: dias cheios, compromissos importantes, dias de chuva. Não invente eventos externos."""


def schema_for(kind: str) -> dict:
    props = dict(BASE_PROPERTIES)
    required = list(props)
    if NEWS_COUNT[kind]:
        props["news"] = {"type": "array", "items": _news_item}
        required.append("news")
    if kind == "saturday":
        props["week_review"] = {
            "type": "object",
            "properties": {"stories": {"type": "array", "items": _story}, "markets": {"type": "string"}},
            "required": ["stories", "markets"],
        }
        required.append("week_review")
    if kind == "sunday":
        props["week_ahead"] = {
            "type": "object",
            "properties": {"intro": {"type": "string"}, "highlights": {"type": "array", "items": {"type": "string"}}},
            "required": ["intro", "highlights"],
        }
        required.append("week_ahead")
    return {"type": "object", "properties": props, "required": required}


def build_prompt(kind: str, ctx: dict, data: dict) -> str:
    tasks = ""
    if NEWS_COUNT[kind]:
        tasks += NEWS_TASK.format(n=NEWS_COUNT[kind])
    if kind == "saturday":
        tasks += SATURDAY_TASK
    if kind == "sunday":
        tasks += SUNDAY_TASK.format(reader=ctx["reader"])
    briefing_extra = {
        "saturday": " É sábado: tom mais leve, de fim de semana.",
        "sunday": " É domingo: tom leve, e prepare o leitor para a semana.",
    }.get(kind, "")
    guide = GUIDE.format(
        reader=ctx["reader"], city=ctx["city"], today_long=ctx["today_long"],
        edition_label=ctx["edition_label"], briefing_extra=briefing_extra, tasks_extra=tasks,
    )
    return guide + "\n\nDADOS:\n" + json.dumps(data, ensure_ascii=False, indent=1)


def run_claude(prompt: str, schema: dict, model: str, timeout: int, token: str | None) -> dict:
    env = os.environ.copy()
    if token:
        env["CLAUDE_CODE_OAUTH_TOKEN"] = token
    cmd = [
        claude_bin(), "-p",
        "--output-format", "json",
        "--model", model,
        "--json-schema", json.dumps(schema),
        "--tools", "",
        "--strict-mcp-config",
        "--setting-sources", "",
        "--no-session-persistence",
    ]
    # Run from an empty dir so no project CLAUDE.md / settings get picked up.
    with tempfile.TemporaryDirectory() as cwd:
        proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True,
                              timeout=timeout, cwd=cwd, env=env)
    if proc.returncode != 0:
        raise RuntimeError(f"claude exited {proc.returncode}: {(proc.stderr or proc.stdout)[-500:]}")
    outer = json.loads(proc.stdout)
    if outer.get("is_error"):
        raise RuntimeError(f"claude error: {outer.get('result')}")
    out = outer.get("structured_output")
    if out is None:
        out = json.loads(outer["result"])
    return out


def _shorten(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(".,;:") + "…"


def claude_bin() -> str:
    """`claude` from PATH, else the native installer's location (sudo/cron often drop ~/.local/bin)."""
    found = os.getenv("CLAUDE_BIN") or shutil.which("claude")
    if found:
        return found
    local = Path.home() / ".local" / "bin" / "claude"
    if local.exists():
        return str(local)
    raise RuntimeError("claude CLI not found (install it, or set CLAUDE_BIN in .env)")


def fallback(kind: str, data: dict) -> dict:
    """Raw content when Claude is unavailable: first headlines per section, first history item."""
    out: dict = {"briefing": None, "quote": None, "history": None}
    if data.get("history"):
        h = data["history"][0]
        out["history"] = {"year": h["year"], "text": h["text"]}
    headlines = data.get("headlines") or []
    n = NEWS_COUNT[kind] or 5
    by_section = {s: [h for h in headlines if h["section"] == s] for s in SECTIONS}
    picked = []
    while len(picked) < n and any(by_section.values()):
        for s in SECTIONS:
            if by_section[s] and len(picked) < n:
                h = by_section[s].pop(0)
                picked.append({"id": h["id"], "section": s, "title": h["title"], "summary": _shorten(h["summary"], 160)})
    if kind == "saturday":
        out["week_review"] = {"stories": picked, "markets": None}
    else:
        out["news"] = picked
    if kind == "sunday":
        out["week_ahead"] = None
    return out
