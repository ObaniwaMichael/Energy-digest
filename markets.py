"""Free market snapshot from Yahoo Finance's public chart endpoint (best effort, no key)."""
import logging
import requests

log = logging.getLogger("markets")
SYMBOLS = [("Brent Crude", "BZ=F", "$/bbl"), ("WTI Crude", "CL=F", "$/bbl"),
           ("Henry Hub Gas", "NG=F", "$/MMBtu")]


def snapshot():
    out = []
    for label, sym, unit in SYMBOLS:
        try:
            r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}",
                             params={"range": "5d", "interval": "1d"},
                             headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            meta = r.json()["chart"]["result"][0]["meta"]
            price, prev = meta["regularMarketPrice"], meta["chartPreviousClose"]
            out.append({"label": label, "unit": unit, "price": round(price, 2),
                        "change_pct": round((price - prev) / prev * 100, 2)})
        except Exception as exc:
            log.warning("market %s failed: %s", sym, exc)
    return out
