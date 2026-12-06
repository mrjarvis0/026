"""Past delisting announcements, as far back as each exchange's public list goes (cached on disk).

OKX pages back to 2024, Bitget walks back with a cursor, Binance pages (paced: it answers 429 quickly).
KuCoin's list holds only the last few weeks, so it has no history here.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from .http import get_json
from .text_feeds import announcements as feeds

HISTORY_DIR = Path(__file__).resolve().parents[1] / "memory" / "history"
FRESH_S = 24 * 3600
PACE_S = 0.5
_OKX = "https://www.okx.com/api/v5/support/announcements?annType=announcements-delistings&page={}"
_BITGET = "https://api.bitget.com/api/v2/public/annoucements?annType=symbol_delisting&language=en_US"


def _okx(pages: int) -> list[dict]:
    items = []
    for page in range(1, pages + 1):
        data = (get_json(_OKX.format(page)).get("data") or [{}])[0]
        items += [feeds._item("okx", "delisting", d.get("url"), d.get("title"), d.get("url"), d.get("pTime"))
                  for d in data.get("details") or []]
        if page >= int(data.get("totalPage") or 1):
            break
        time.sleep(PACE_S)
    return items


def _bitget(pages: int) -> list[dict]:
    items, cursor = [], None
    for _ in range(pages):
        rows = get_json(_BITGET + (f"&cursor={cursor}" if cursor else "")).get("data") or []
        if not rows:
            break
        items += [feeds._item("bitget", "delisting", r.get("annId"), r.get("annTitle"), r.get("annUrl"), r.get("cTime"))
                  for r in rows]
        cursor = rows[-1].get("annId")
        time.sleep(PACE_S)
    return items


def fetch(exchange: str, pages: int) -> list[dict]:
    if exchange == "okx":
        return _okx(pages)
    if exchange == "bitget":
        return _bitget(pages)
    if exchange == "binance":
        return feeds.binance_history("delisting", pages)
    raise KeyError(exchange)


def load(exchange: str, pages: int, folder: Path | None = None, refresh: bool = False) -> list[dict]:
    """The cached list when it is under a day old, else a fresh fetch (saved)."""
    path = Path(folder or HISTORY_DIR) / f"{exchange}.json"
    if not refresh:
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
            if time.time() - cached["fetched_at"] < FRESH_S and cached["pages"] >= pages:
                return cached["items"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    items = fetch(exchange, pages)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"fetched_at": time.time(), "pages": pages,
                               "at": datetime.now(timezone.utc).isoformat(), "items": items}), encoding="utf-8")
    os.replace(tmp, path)
    return items
