"""Public hack lists -> plain rows (layer: normalization). Pure functions; every text here comes from strangers.

A row: name, day (UTC), usd (None = not stated), method, text, url (kept, never opened), alert_ms, bridge.
"""
from __future__ import annotations

import html
import re
from datetime import datetime, timedelta, timezone

X_EPOCH_MS = 1_288_834_974_657
MAX_TEXT = 600
NOT_JUDGED = {"USDT", "USDC", "DAI", "FDUSD", "TUSD", "USDE", "USDP", "BUSD", "PYUSD", "RLUSD", "USD1", "WBTC", "WBETH", "BNSOL",
              "PAXG", "XAUT", "EUR"}
FILLER = {"protocol", "finance", "network", "bridge", "exchange", "dao", "labs", "chain", "l1", "l2", "v1", "v2", "v3", "v4", "defi",
          "the", "dex", "swap", "token", "coin", "io", "fi", "app", "wallet", "crosschain", "foundation", "blockchain"}
_POST = re.compile(r"^https?://(?:www\.|mobile\.)?(?:x|twitter)\.com/[^/?#]+/status/(\d{15,20})")
_SCALE = {"": 1, "k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "b": 1e9, "billion": 1e9}


def _clean(fragment: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", fragment))
    return re.sub(r"[\s\u200b\u200c\u200d\ufeff]+", " ", text).strip()


def usd(text: str) -> float | None:
    """Dollars, or None: "120 ETH" is not turned into dollars."""
    m = re.match(r"^\s*\$\s*([\d,]+(?:\.\d+)?)\s*([a-z]*)\s*$", text or "", re.I)
    if not m or m[2].lower() not in _SCALE:
        return None
    return float(m[1].replace(",", "")) * _SCALE[m[2].lower()]


def alert_ms(url: str | None) -> int | None:
    """When an X post was written: its number holds the time."""
    m = _POST.match(url or "")
    return (int(m[1]) >> 22) + X_EPOCH_MS if m else None


def _near(ms: int | None, day: datetime) -> int | None:
    """The time, if it can belong to that day (a day early for time zones, three late for a slow alarm)."""
    if ms is None:
        return None
    at = datetime.fromtimestamp(ms / 1000, timezone.utc)
    return ms if day - timedelta(days=1) <= at < day + timedelta(days=4) else None


def slowmist(page: str) -> list[dict]:
    out = []
    for item in re.findall(r"<li>(.*?)</li>", page or "", re.S):
        day = re.search(r'class="time">\s*(\d{4}-\d{2}-\d{2})\s*<', item)
        name = re.search(r"Hacked target:\s*</em>(.*?)</h3>", item, re.S)
        if not day or not name or not _clean(name[1]):
            continue
        try:
            at = datetime.fromisoformat(day[1]).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        text = re.search(r"Description of the event:\s*</em>(.*?)</p>", item, re.S)
        loss = re.search(r"Amount of loss:\s*</em>(.*?)</span>", item, re.S)
        how = re.search(r"Attack method:\s*</em>(.*?)</span>", item, re.S)
        link = re.search(r'class="link-reference">\s*<a href="(https?://[^"]+)"', item)
        url = html.unescape(link[1])[:300] if link else None
        out.append({"name": _clean(name[1])[:120], "day": day[1], "usd": usd(_clean(loss[1])) if loss else None,
                    "method": (_clean(how[1])[:80] or None) if how else None, "text": _clean(text[1])[:MAX_TEXT] if text else "",
                    "url": url, "alert_ms": _near(alert_ms(url), at),
                    "bridge": bool(re.search(r"\bbridge\b", _clean(name[1]), re.I))})
    return out


def llama(payload: object) -> list[dict]:
    out = []
    for r in payload if isinstance(payload, list) else []:
        if not isinstance(r, dict) or not isinstance(r.get("date"), int) or not isinstance(r.get("name"), str) or not r["name"].strip():
            continue
        amount = r.get("amount")
        out.append({"name": r["name"].strip()[:120], "day": datetime.fromtimestamp(r["date"], timezone.utc).date().isoformat(),
                    "usd": float(amount) if isinstance(amount, (int, float)) and amount > 0 else None,
                    "method": r.get("technique") if isinstance(r.get("technique"), str) else None, "text": "", "url": None,
                    "alert_ms": None, "bridge": bool(r.get("bridgeHack"))})
    return out


def key(name: str) -> str:
    """A name without filler words, case and signs: "Curve Finance" and "curve" are one target."""
    words = [w for w in re.findall(r"[a-z0-9]+", name.lower()) if w not in FILLER]
    return "".join(words)


def names(coins: dict[str, str]) -> dict[str, str | None]:
    """key -> ticker, from {ticker: full name}; None where two coins share a name."""
    book: dict[str, str | None] = {}
    for ticker, full in coins.items():
        k = key(full)
        if k:
            book[k] = None if k in book and book[k] != ticker else ticker
    return book


def coin_book(assets: dict[str, str], protocols: list[tuple[str, str]], listed: set[str]) -> dict[str, str | None]:
    """key -> ticker for coins traded on Binance: by Binance's own coin names, then by protocols whose token is one of them
    (SushiSwap -> SUSHI). Where the two disagree there is no coin."""
    book = names({t: n for t, n in assets.items() if t in listed})
    for name, ticker in protocols:
        k = key(name)
        if k and ticker in listed:
            book[k] = ticker if book.get(k, ticker) == ticker else None
    return book


def coin(name: str, book: dict[str, str | None]) -> str | None:
    ticker = book.get(key(name)) if key(name) else None
    return None if ticker in NOT_JUDGED else ticker
