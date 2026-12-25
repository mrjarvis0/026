"""The hack feed: two public lists -> store. One poll = one page of SlowMist and DefiLlama's list, each isolated."""
from __future__ import annotations

import json
import time
from pathlib import Path

from agents.A003_DeFi_Flow_Intelligence.normalization import incidents as inc
from agents.A003_DeFi_Flow_Intelligence.sensors import defillama, slowmist
from agents.A003_DeFi_Flow_Intelligence.sensors.http import Fetcher, get_json
from agents.A003_DeFi_Flow_Intelligence.store.db import Store

NAMES_FILE = Path(__file__).resolve().parent / "memory" / "coin_names.json"
NAMES_URL = "https://www.binance.com/bapi/asset/v2/public/asset/asset/get-all-asset"  # what Binance's own site reads; undocumented
LISTED_URL = "https://api.binance.com/api/v3/ticker/price"  # only its list of symbols is used
NAMES_MAX_AGE_S = 7 * 86400
KEEP_DAYS = 60  # of DefiLlama's list back to 2011


def coin_names(now: int, path: Path = NAMES_FILE, fetcher: Fetcher | None = None) -> dict[str, str | None]:
    """key -> ticker of the coins on Binance, read once a week; an old copy is better than none."""
    try:
        have = json.loads(path.read_text(encoding="utf-8"))
        have = have if isinstance(have["book"], dict) and isinstance(have["at"], int) else None
    except (OSError, ValueError, KeyError, TypeError):
        have = None  # missing, torn or of an older make: read again, never stuck on it
    if have and now - have["at"] < NAMES_MAX_AGE_S:
        return have["book"]
    try:
        _, assets, _ = get_json(NAMES_URL, "D147", "binance", fetcher)
        _, prices, _ = get_json(LISTED_URL, "D147", "binance", fetcher)
        _, protocols, _ = defillama.protocols(fetcher)
        book = inc.coin_book({a["assetCode"]: a["assetName"] for a in assets["data"] if a.get("assetCode") and a.get("assetName")},
                             [(p["name"], str(p.get("symbol") or "").upper()) for p in protocols if isinstance(p.get("name"), str)],
                             {p["symbol"][:-4] for p in prices if p["symbol"].endswith("USDT")})
        if not book:
            raise ValueError("no coin names in the answer")
    except Exception:
        if have:
            return have["book"]
        raise
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"at": now, "book": book}, ensure_ascii=False), encoding="utf-8")
    return book


def poll(store: Store, now: int | None = None, fetcher: Fetcher | None = None, names_file: Path = NAMES_FILE) -> int:
    """0 = both lists and the coin names answered. A list that cannot be read is said so and is never "no hacks"."""
    now, failed = now or int(time.time()), 0
    try:
        book = coin_names(now, names_file, fetcher)
    except Exception as e:
        failed, book = 1, {}
        print(f"[A003] coin names: FAILED ({type(e).__name__}: {e}) - incidents carry no coin")

    def read(source: str, source_id: str, get, parse) -> None:
        nonlocal failed
        try:
            _, payload, prov = get(fetcher)
            rows = parse(payload)
            if not rows:
                raise ValueError("not one entry could be read: has the format changed?")
            rows = [r for r in rows if r["day"] >= time.strftime("%Y-%m-%d", time.gmtime(now - KEEP_DAYS * 86400))]
            coins = {inc.key(r["name"]): c for r in rows if (c := inc.coin(r["name"], book))}
            new = store.add_incidents(source, rows, now, prov, coins)
            store.mark_observed(source_id, "incidents", now)
            print(f"[A003] {source}: {len(rows)} hacks in {KEEP_DAYS} days, {new} new")
        except Exception as e:
            failed = 1
            print(f"[A003] {source}: FAILED ({type(e).__name__}: {e}) - no claim possible from this list")
    read("slowmist", "D146", slowmist.newest, inc.slowmist)
    read("defillama", "D007", defillama.hacks, inc.llama)
    return failed
