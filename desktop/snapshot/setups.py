"""Which coins, stocks or pairs match a chart setup on their last finished day, next to what such matches were worth in the past.
The rules are the ones that were measured (research/setups/study.py), not a copy. A match is a fact about the chart, never advice."""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

DAY = 86400
KEEP_S = 1800  # days change once a day; asking 50 times again on every look is rude to the sources
MIN_DAYS = 60


def _json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=10) as r:
        return json.load(r)


def _coin(symbol):
    rows = _json(f"https://data-api.binance.vision/api/v3/klines?symbol={symbol.replace('/', '')}&interval=1d&limit=365")
    return [(r[0] / 1000, float(r[4])) for r in rows]


def finished(market, symbol, rows, now):
    """Closes of days that are over. The day in progress would match a rule now and not tonight."""
    today = int(now // DAY)
    over_at = 86400 if market != "stock" else (10 * 3600 + 300 if symbol.endswith(".NS") else 21 * 3600 + 300)  # UTC, winter time: in summer an hour late, never early
    out = {}
    for t, c in rows:
        d = int((t + (7200 if market == "fx" else 0)) // DAY)  # a currency day opens at 23:00 or 00:00 UTC
        if c is not None and (d < today or (d == today and now % DAY >= over_at)):
            out[d] = c
    return out


def with_last(days, today):
    """Rows of (time, close). For hours after New York closes, Yahoo leaves that day's close empty: the last price of the day fills it."""
    rows = list(zip(days.get("timestamp") or [], days.get("close") or []))
    seen = [(t, c) for t, c in zip((today or {}).get("timestamp") or [], (today or {}).get("close") or []) if c is not None]
    return rows + [(rows[-1][0], seen[-1][1])] if rows and seen and rows[-1][1] is None and seen[-1][0] // DAY == rows[-1][0] // DAY else rows


def _fetch(root, market, now):
    """{symbol: {day number: close}} and the symbols that gave nothing."""
    if market == "crypto":
        live = json.loads((Path(root) / "data" / "market" / "live.json").read_text(encoding="utf-8"))
        symbols = sorted(live.get("light") or {})

        def one(s):
            try:
                return s, finished(market, s, _coin(s), now)
            except Exception:  # noqa: BLE001 - reported as missing
                return s, {}
        with ThreadPoolExecutor(8) as pool:
            got = dict(pool.map(one, symbols))
    else:
        symbols = [s for s, _ in json.loads((Path(root) / "desktop" / "markets.json").read_text(encoding="utf-8"))[market]]
        tick = {(s.replace("/", "") + "=X" if market == "fx" else s): s for s in symbols}
        names, got = list(tick), {s: {} for s in symbols}

        def some(job):
            part, span = job
            try:
                return _json(f"https://query2.finance.yahoo.com/v8/finance/spark?{span}&symbols=" + ",".join(map(urllib.parse.quote, part)))
            except Exception:  # noqa: BLE001 - reported as missing
                return {}
        parts = [names[i:i + 20] for i in range(0, len(names), 20)]
        with ThreadPoolExecutor(3) as pool:
            jobs = [(p, span) for span in ("range=1y&interval=1d", "range=1d&interval=15m") for p in parts]
            answers = list(pool.map(some, jobs))
        days, last = ({k: v for j in half for k, v in j.items()} for half in (answers[:len(parts)], answers[len(parts):]))
        for k, v in days.items():
            if k in tick:
                got[tick[k]] = finished(market, tick[k], with_last(v, last.get(k)), now)
    return {s: d for s, d in got.items() if len(d) >= MIN_DAYS}, [s for s in symbols if len(got.get(s, {})) < MIN_DAYS]


def snapshot(root, market, now=None, fetch=_fetch):
    from research.setups.study import rules  # needs the repository root on sys.path
    import numpy as np

    now = time.time() if now is None else now
    cache = Path(root) / "data" / "app" / f"setups-{market}.json"
    try:
        old = json.loads(cache.read_text(encoding="utf-8"))
        if 0 <= now - old["asOf"] < KEEP_S:
            return old
    except (OSError, ValueError, KeyError):
        pass
    closes, missing = fetch(root, market, now)
    if not closes:
        raise RuntimeError("no daily prices could be read")
    measured = json.loads((Path(root) / "research" / "setups" / f"results_{market}.json").read_text(encoding="utf-8"))
    last = {s: max(d) for s, d in closes.items()}
    newest = max(last.values())
    old = sorted(s for s, d in last.items() if d < newest - (0 if market == "crypto" else 4))  # weekends and holidays differ by country; a coin has none: it stopped trading
    rows = {}
    for s, d in closes.items():
        days = sorted(d)
        for name, (sign, on) in rules(np.array([d[x] for x in days], float)).items():
            r = rows.setdefault(name, {"rule": name, "up": sign > 0, "symbols": []})
            if on[-1] and s not in old:
                r["symbols"].append(s)
    for r in rows.values():
        r["past"] = [{"ahead": k.split("|")[1], **v} for k, v in measured["results"].items() if k.split("|")[0] == r["rule"]]
    iso = [datetime.fromtimestamp(d * DAY, timezone.utc).strftime("%Y-%m-%d") for d in (min(d for s, d in last.items() if s not in old), newest)]
    out = {"asOf": now, "market": market, "days": iso, "scanned": len(closes) - len(old), "missing": missing, "stopped": old, "rows": list(rows.values()),
           "measured": {k: measured[k] for k in ("symbols", "fee_pct", "tests")} | {"years": round((measured["to_day"] - measured["from_day"]) / 365.25), "passed": sum(v["passes"] for v in measured["results"].values())}}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out), encoding="utf-8")
    return out
