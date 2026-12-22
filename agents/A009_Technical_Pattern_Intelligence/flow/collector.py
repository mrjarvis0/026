"""Collects the top-200 taker flow and the top-trader long share, writes data/home/flow.json and data/home/toptraders.json atomically."""
from __future__ import annotations

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from . import netflow, toptraders, universe
from .http import Guard, get_json

SPOT_HOSTS = ["https://data-api.binance.vision", "https://api.binance.com"]
FAPI = "https://fapi.binance.com"
COINGECKO = "https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=250&page=1&sparkline=false"
TIERS = (("top20", 1, 20), ("r21_100", 21, 100), ("r101_200", 101, 200))
THIN_USD = 100e6  # under this much 24 h volume the buy/sell ratio is noise (spec 5.9)


def iso(ms_or_s: float, ms: bool = False) -> str:
    return datetime.fromtimestamp(ms_or_s / (1000 if ms else 1), timezone.utc).isoformat(timespec="seconds")


def write_atomic(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)  # readers see the old file or the new one, never half of one


def _sum(items: list[tuple[float, float, float]]) -> dict:
    nets = [n for n, _, _ in items]
    quote = sum(q for _, _, q in items)
    return {"net": round(sum(nets)), "bought": round(sum(n for n in nets if n > 0)), "sold": round(sum(n for n in nets if n < 0)),
            "coinsBought": sum(1 for n in nets if n > 0), "coinsSold": sum(1 for n in nets if n < 0), "coins": len(nets),
            "buyShare": round(sum(b for _, b, _ in items) / quote, 4) if quote > 0 else None}


def summarise(per_coin: list[dict]) -> dict:
    """per_coin: [{rank, flows: {window: {net, buy, quote} | None}}]. Bought = sum of coins with net buying, sold = sum of coins with net selling."""
    out = {}
    for w in netflow.WINDOWS:
        rows = [(c["rank"], (f["net"], f["buy"], f["quote"])) for c in per_coin for f in [c["flows"].get(w)] if f]
        win = _sum([t for _, t in rows])
        win["tiers"] = {name: _sum([t for r, t in rows if lo <= r <= hi]) for name, lo, hi in TIERS}
        out[w] = win
    return out


def collect(root, now: float | None = None, get=get_json, workers: int = 8, n: int = 200, guard: Guard | None = None) -> dict:
    root, now = Path(root), time.time() if now is None else now
    now_ms = int(now * 1000)
    guard = guard or Guard()
    started = time.time()

    def spot(path: str):
        err = None
        for host in SPOT_HOSTS:
            try:
                return get(host + path, guard=guard)
            except OSError as exc:
                err = exc
        raise err

    tickers = spot("/api/v3/ticker/24hr")
    try:
        cg = get(COINGECKO)
    except OSError:
        cg = None  # tiers then use 24 h volume rank, and the file says so
    coins, how = universe.pick_universe(tickers, cg, n)

    def fetch_klines(c):
        try:
            return c["symbol"], netflow.parse_klines(spot(f"/api/v3/klines?symbol={quote(c['symbol'], safe='')}&interval=1h&limit=169")), None
        except (OSError, ValueError) as exc:
            return c["symbol"], None, f"{type(exc).__name__}: {exc}"[:160]

    with ThreadPoolExecutor(workers) as pool:
        klines = {sym: (cs, err) for sym, cs, err in pool.map(fetch_klines, coins)}

    per_coin, failed = [], []
    for c in coins:
        cs, err = klines[c["symbol"]]
        if cs is None:
            failed.append({"symbol": c["base"], "error": err})
            continue
        flows = netflow.window_flows(cs, now_ms)
        per_coin.append({**c, "flows": flows, "spark": netflow.spark(cs, now_ms), "buyShare24h": round(flows["24h"]["buy"] / flows["24h"]["quote"], 4) if flows["24h"] and flows["24h"]["quote"] > 0 else None})

    flow = {"schema": 1, "asOf": iso(now), "windowEnd": iso(now_ms // netflow.HOUR_MS * netflow.HOUR_MS, ms=True),
            "source": {"market": "Binance spot USDT pairs, hourly klines (closed candles only)", "rank": how, "mcRanked": sum(1 for c in coins if c["mcRank"] is not None), "universe": len(coins), "ok": len(per_coin), "failed": failed,
                       "note": "net = taker buys minus taker sells in dollars; a coin with fewer closed candles than a window has no number for it; coins CoinGecko's top 250 did not list are ranked after the others, by 24 h volume"},
            "windows": summarise(per_coin),
            "coins": [{"symbol": c["base"], "rank": c["rank"], "mcRank": c["mcRank"], "quoteVolume24h": round(c["quoteVolume"]), "thin": c["quoteVolume"] < THIN_USD,
                       "net": {w: (round(f["net"]) if f else None) for w, f in c["flows"].items()}, "buyShare24h": c["buyShare24h"], "spark": c["spark"]} for c in per_coin]}
    write_atomic(root / "data" / "home" / "flow.json", flow)

    # top traders: only coins that have a USDT perpetual
    try:
        perps = {x["symbol"] for x in get(FAPI + "/fapi/v1/ticker/price")}
    except OSError:
        perps = set()

    def fetch_top(c):
        try:
            return c["symbol"], toptraders.parse(get(f"{FAPI}/futures/data/topLongShortPositionRatio?symbol={quote(c['symbol'], safe='')}&period=1h&limit=24", guard=guard)), None
        except OSError as exc:
            return c["symbol"], None, f"{exc}"[:160]

    with ThreadPoolExecutor(workers) as pool:
        tops = {sym: (t, err) for sym, t, err in pool.map(fetch_top, [c for c in coins if c["symbol"] in perps])}
    tcoins, tfailed = [], []
    for c in coins:
        if c["symbol"] not in tops:
            continue
        t, err = tops[c["symbol"]]
        if t is None:
            tfailed.append({"symbol": c["base"], "error": err or "no data"})
        else:
            tcoins.append({"symbol": c["base"], "rank": c["rank"], **t})
    top = {"schema": 1, "asOf": iso(now), "proxy": True, "validated": False,
           "source": {"market": "Binance USDT perpetuals, topLongShortPositionRatio, 1 h", "coins": len(tcoins), "failed": tfailed,
                      "note": "proxy for smart money: Binance picks the top traders, nobody can check it, it has no measured error rate"},
           "aggregate": toptraders.aggregate(tcoins), "coins": tcoins}
    write_atomic(root / "data" / "home" / "toptraders.json", top)
    return {"coins": len(coins), "flowOk": len(per_coin), "flowFailed": len(failed), "topTraders": len(tcoins), "topFailed": len(tfailed), "rank": how, "seconds": round(time.time() - started, 1)}
