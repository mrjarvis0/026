"""What the AI trading bots of nof1.ai's Alpha Arena actually did, from Hyperliquid's public fill records.

    python research/alpha_arena/study.py fetch     # public API, no key; about 10 minutes (rate limit)
    python research/alpha_arena/study.py report

Addresses and the page's own fill / fee figures (accounts.csv) come from
https://tradingagentstack.com/alpha-arena-results/ ; the figures are there to check our download against.
Not counted: funding payments, and positions still open when the season ended.
Raw fills go to data/research/alpha_arena/ (git-ignored).
"""
import csv
import json
import statistics as st
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE.parents[1] / "data" / "research" / "alpha_arena"
API = "https://api.hyperliquid.xyz/info"
STAKE = 10_000.0                       # each account started with about this many USD
SEASONS = {"1": ("2025-10-15", "2025-11-05"), "1.5": ("2025-11-17", "2025-12-05")}     # downloaded
# counted: found by matching the fill counts on the results page (season closes 5 pm US Eastern)
WINDOW = {"1": ("2025-10-17T00:00", "2025-11-03T22:00"), "1.5": ("2025-11-19T00:00", "2025-12-03T22:00")}
HOLDS = [(0, 15, "under 15 min"), (15, 60, "15 min - 1 h"), (60, 240, "1 - 4 h"), (240, 1440, "4 - 24 h"),
         (1440, 10**9, "over 1 day")]


def accounts() -> list[dict]:
    with open(HERE / "accounts.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _ms(day: str) -> int:
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp() * 1000)


def _post(body: dict) -> list:
    req = urllib.request.Request(API, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    for wait in (15, 30, 60, 90, 0):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError) as exc:
            if not wait:
                raise
            print(f"    retry in {wait}s ({exc})", flush=True)
            time.sleep(wait)


def fetch() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for a in accounts():
        out = RAW / f"{a['address']}.json"
        if out.exists():
            continue
        start, end = SEASONS[a["season"]]
        since, seen = _ms(start), {}
        while True:
            page = _post({"type": "userFillsByTime", "user": a["address"], "startTime": since, "endTime": _ms(end)})
            new = [f for f in page if f["tid"] not in seen]
            seen.update((f["tid"], f) for f in new)
            time.sleep(1 + len(page) / 20 * 0.06)     # stays under the 1200 weight per minute limit
            if len(page) < 2000 or not new:
                break
            since = max(f["time"] for f in page)
        out.write_text(json.dumps(sorted(seen.values(), key=lambda f: (f["time"], f["tid"]))), encoding="utf-8")
        print(f"{a['model']} {a['mode']}: {len(seen)} fills (page says {a['page_fills']})", flush=True)


def round_trips(fills: list[dict]) -> list[dict]:
    """Flat-to-flat trades per coin: entry to the moment the position is zero again (or changes side)."""
    open_, done = {}, []
    for f in fills:
        coin, sz, px = f["coin"], float(f["sz"]), float(f["px"])
        signed = sz if f["side"] == "B" else -sz
        before = float(f["startPosition"])
        after = before + signed
        t = open_.get(coin)
        if t is None:
            if abs(before) > 1e-9:        # position opened before our window: not a whole trade
                continue
            t = open_[coin] = {"coin": coin, "start": f["time"], "side": "long" if signed > 0 else "short",
                               "pnl": 0.0, "fees": 0.0, "peak": 0.0, "avg": px, "added_to_loser": False, "liq": False}
        if abs(after) > abs(before) + 1e-12:                       # adding to the position
            if abs(before) > 1e-9:
                if (px < t["avg"]) == (t["side"] == "long") and px != t["avg"]:
                    t["added_to_loser"] = True
                t["avg"] = (t["avg"] * abs(before) + px * sz) / abs(after)
            t["peak"] = max(t["peak"], abs(after) * px)
        t["pnl"] += float(f.get("closedPnl") or 0)
        t["fees"] += float(f.get("fee") or 0)
        t["liq"] = t["liq"] or bool(f.get("liquidation"))
        if abs(after) < 1e-9 or (before and after * before < 0):
            t["minutes"] = (f["time"] - t["start"]) / 60_000
            done.append(open_.pop(coin))
    return done


def summary(fills: list[dict]) -> dict:
    trips = round_trips(fills)
    net = [t["pnl"] - t["fees"] for t in trips]
    wins, losses = [x for x in net if x > 0], [x for x in net if x <= 0]
    return {"fills": len(fills), "trades": len(trips),
            "gross": sum(float(f.get("closedPnl") or 0) for f in fills),
            "fees": sum(float(f.get("fee") or 0) for f in fills),
            "taker": sum(bool(f.get("crossed")) for f in fills) / max(1, len(fills)),
            "win_rate": len(wins) / max(1, len(trips)),
            "avg_win": st.mean(wins) if wins else 0.0, "avg_loss": st.mean(losses) if losses else 0.0,
            "med_minutes": st.median(t["minutes"] for t in trips) if trips else 0.0,
            "med_size": st.median(t["peak"] for t in trips) / STAKE if trips else 0.0,
            "max_size": max((t["peak"] for t in trips), default=0.0) / STAKE,
            "added_to_loser": [t for t in trips if t["added_to_loser"]],
            "liquidated": sum(t["liq"] for t in trips), "trips": trips}


def report() -> None:
    rows = []
    for a in accounts():
        path = RAW / f"{a['address']}.json"
        if path.exists():
            lo, hi = map(_ms, WINDOW[a["season"]])
            fills = [f for f in json.loads(path.read_text(encoding="utf-8")) if lo <= f["time"] < hi]
            rows.append({**a, **summary(fills)})
    print(f"accounts downloaded: {len(rows)} of {len(accounts())}")
    gap = [r["gross"] - r["fees"] - float(r["page_pnl"]) for r in rows]
    print(f"check against the results page: fill count equal for "
          f"{sum(r['fills'] == int(r['page_fills']) for r in rows)} of {len(rows)}; fees {sum(r['fees'] for r in rows):.0f} vs "
          f"{sum(float(r['page_fees']) for r in rows):.0f}; our net minus page PnL (no funding, no open positions): "
          f"median {st.median(gap):.0f}, largest {max(gap, key=abs):.0f} USD")
    print(f"{'model':18} {'mode':12} {'fills':>6} {'page':>6} {'trades':>6} {'gross':>8} {'fees':>6} {'net':>8} "
          f"{'win%':>5} {'avgW':>6} {'avgL':>6} {'med min':>7} {'med size':>8} {'max size':>8} {'liq':>3}")
    for r in sorted(rows, key=lambda r: r["gross"] - r["fees"], reverse=True):
        print(f"{r['model'][:18]:18} {r['mode'][:12]:12} {r['fills']:6} {r['page_fills']:>6} {r['trades']:6} "
              f"{r['gross']:8.0f} {r['fees']:6.0f} {r['gross'] - r['fees']:8.0f} {r['win_rate'] * 100:5.0f} "
              f"{r['avg_win']:6.0f} {r['avg_loss']:6.0f} {r['med_minutes']:7.0f} {r['med_size']:7.2f}x "
              f"{r['max_size']:7.2f}x {r['liquidated']:3}")
    trips = [t for r in rows for t in r["trips"]]
    gross, fees = sum(r["gross"] for r in rows), sum(r["fees"] for r in rows)
    print(f"\nALL: accounts up after fees {sum(r['gross'] > r['fees'] for r in rows)} of {len(rows)}; "
          f"gross {gross:.0f}, fees {fees:.0f}, net {gross - fees:.0f} USD; whole trades {len(trips)}")

    def line(label, group):
        net = sum(t["pnl"] - t["fees"] for t in group)
        wins = sum(t["pnl"] > t["fees"] for t in group)
        print(f"  {label:22} {len(group):6} trades  net {net:9.0f}  per trade {net / max(1, len(group)):7.2f}  "
              f"win {wins / max(1, len(group)) * 100:3.0f}%  fees {sum(t['fees'] for t in group):7.0f}")

    print("\nBy holding time")
    for lo, hi, label in HOLDS:
        line(label, [t for t in trips if lo <= t["minutes"] < hi])
    print("\nBy position size (peak notional / stake)")
    for lo, hi in ((0, 0.26), (0.26, 1), (1, 3), (3, 10), (10, 1e9)):
        line(f"{lo:g}x - {hi:g}x", [t for t in trips if lo <= t["peak"] / STAKE < hi])
    print("\nAdded money to a losing position?")
    line("yes", [t for t in trips if t["added_to_loser"]])
    line("no", [t for t in trips if not t["added_to_loser"]])
    print("\nSide")
    line("long", [t for t in trips if t["side"] == "long"])
    line("short", [t for t in trips if t["side"] == "short"])
    print("\nBy account trade count (half with fewer trades vs half with more)")
    ordered = sorted(rows, key=lambda r: r["trades"])
    for label, group in (("fewer trades", ordered[:len(ordered) // 2]), ("more trades", ordered[len(ordered) // 2:])):
        print(f"  {label:13} median net {st.median(r['gross'] - r['fees'] for r in group):8.0f} USD, "
              f"up {sum(r['gross'] > r['fees'] for r in group)} of {len(group)}")
    worst = sorted((t for t in trips), key=lambda t: t["pnl"] - t["fees"])[:max(1, len(trips) // 100)]
    total_loss = sum(t["pnl"] - t["fees"] for t in trips if t["pnl"] <= t["fees"])
    print(f"\nThe worst 1% of trades ({len(worst)}) are {sum(t['pnl'] - t['fees'] for t in worst) / total_loss * 100:.0f}% "
          f"of all money lost")


if __name__ == "__main__":
    {"fetch": fetch, "report": report}[sys.argv[1]]()
