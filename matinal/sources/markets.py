"""Market quotes: Yahoo Finance chart API, with AwesomeAPI as fallback for FX/BTC."""

from . import client

# key, label, yahoo symbol, awesomeapi pair, prefix, decimals, trades on weekends
INSTRUMENTS = [
    ("usd", "Dólar", "USDBRL=X", "USDBRL", "R$ ", 2, False),
    ("eur", "Euro", "EURBRL=X", "EURBRL", "R$ ", 2, False),
    ("btc", "Bitcoin", "BTC-USD", "BTCUSD", "US$ ", 0, True),
    ("ibov", "Ibovespa", "^BVSP", None, "", 0, False),
    ("spx", "S&P 500", "^GSPC", None, "", 0, False),
]


def fmt_br(value: float, decimals: int) -> str:
    s = f"{value:,.{decimals}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def _pct(a: float, b: float) -> float:
    return (a / b - 1) * 100 if b else 0.0


def _yahoo(http, symbol: str) -> tuple[float, list[float]]:
    """Returns (last price, daily closes)."""
    resp = http.get(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
        params={"range": "1mo", "interval": "1d"},
    )
    resp.raise_for_status()
    res = resp.json()["chart"]["result"][0]
    closes = [c for c in res["indicators"]["quote"][0]["close"] if c is not None]
    last = res["meta"].get("regularMarketPrice") or closes[-1]
    return last, closes


def fetch_markets() -> list[dict]:
    out = []
    awesome = None
    with client() as http:
        for key, label, ysym, apair, prefix, dec, weekends in INSTRUMENTS:
            item = {"key": key, "label": label}
            try:
                last, closes = _yahoo(http, ysym)
                # The last close may be today's partial bar; compare against the one before it.
                prev = closes[-2] if len(closes) >= 2 else closes[-1]
                week_back = 8 if weekends else 6
                week_ref = closes[-week_back] if len(closes) >= week_back else closes[0]
                item.update(value=last, day_pct=_pct(last, prev), week_pct=_pct(last, week_ref))
            except Exception:
                if not apair:
                    continue
                if awesome is None:
                    r = http.get("https://economia.awesomeapi.com.br/json/last/USD-BRL,EUR-BRL,BTC-USD")
                    r.raise_for_status()
                    awesome = r.json()
                q = awesome[apair]
                item.update(value=float(q["bid"]), day_pct=float(q["pctChange"]), week_pct=None)
            item["value_fmt"] = prefix + fmt_br(item["value"], dec)
            out.append(item)
    if not out:
        raise RuntimeError("no market data available")
    return out
