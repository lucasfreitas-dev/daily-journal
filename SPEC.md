# Daily Journal — Spec

A one-page A4 newspaper printed every morning on the HP Smart Tank 584, in Portuguese (BR).

## Content

| Section | Source | Notes |
|---|---|---|
| Masthead | — | Name (TBD) + `Sexta-feira, 11 de dezembro de 2026` + edition number |
| Briefing | Claude | 3–5 sentences that tie the day together: meetings, weather warnings, a notable market move, the top story |
| Agenda | Google Calendar (secret iCal URL) | Today's events in time order; all-day events at the top |
| Weather | Open-Meteo (free, no key) | Campos dos Goytacazes/RJ (-21.75, -41.32): min/max, rain %, hourly strip (6h/9h/12h/15h/18h/21h), UV |
| News | RSS → Claude curation | ~50 headlines in, 5–7 out, each with a 1–2 line PT-BR summary. Topics: Tech/dev, World, Finance |
| Markets | AwesomeAPI + Yahoo/brapi | USD/BRL, EUR/BRL, BTC, Ibovespa, S&P 500: previous close + daily change with ▲▼ |
| Corner | Wikipedia "On this day" + Claude | One "today in history" fact + a quote of the day |

### Weekend edition (Sat/Sun)
- **Saturday — Week in review:** the week's top stories and market moves (built from the daily picks stored during the week).
- **Sunday — Next week preview:** the week's calendar from Monday onward + known big events (e.g. Copom, Fed, product launches).
- Lighter, more relaxed layout.

### Look
- One A4 page, newspaper-style typography, mostly black and white.
- Color accents only for weather icons and the market ▲ (green) / ▼ (red) arrows.

## Schedule
- Prints at **06:30 every day** (America/Sao_Paulo); the job starts at ~06:20 to give generation time.

## Failure policy
- **Print what works.** A section whose source fails is left out. If Claude is unavailable,
  the page prints the raw data (headlines, numbers, events) with no summaries.

## Architecture

```
VPS (cron 06:20)
 ├─ fetch: iCal, Open-Meteo, RSS, finance APIs, Wikipedia
 ├─ claude -p  (Claude subscription via CLAUDE_CODE_OAUTH_TOKEN) → JSON
 ├─ render: Jinja2 HTML → WeasyPrint → PDF
 ├─ store: daily picks in SQLite (for the weekend review)
 └─ print: IPP over WireGuard ──► Mikrotik ──► HP 584 (ipp://<printer-lan-ip>/ipp/print)
```

- Python project, deployed to the VPS (systemd timer or cron).
- WireGuard tunnel between the VPS and Mikrotik (RouterOS 7). The firewall allows the VPS
  peer to reach only the printer's IP on port 631.
- The printer gets a DHCP reservation so its address never changes.
