"""15-minute direction call (UP / DOWN / NO CALL) from the minute rows record.py writes. Research only: it
names no trade, places no order. Rule and pass test are frozen in docs/superpowers/specs/2026-12-21-direction15-design.md.

    python direction15.py run HOME        a line per coin at :00 :15 :30 :45 UTC, then the scoreboard
    python direction15.py report [COIN..] scoreboard replayed from everything recorded so far
"""
from __future__ import annotations

import csv
import math
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLOW, OUT = HERE / "data" / "flow", HERE / "data" / "direction"
WINDOW, MIN_GOOD, GOOD_S, NEED, FLAT = 15, 12, 50, 4, 0.0005  # minutes; good minutes needed; votes needed; flat = 0.05 %
FMT = "%Y-%m-%dT%H:%M"
# dead-bands are fixed here, before looking at any HOME outcome (the calibration knobs of the rule)
BAND = {"book": 0.15, "taker": 0.05, "big": 0.2, "move": 0.003, "oi": 0.003, "liq": 0.5}


def num(row: dict, key: str):
    v = row.get(key)
    return float(v) if v not in (None, "") else None


def sgn(x, band: float) -> int:
    return 0 if x is None or abs(x) < band else (1 if x > 0 else -1)


def avg(rows: list[dict], key: str):
    v = [x for x in (num(r, key) for r in rows) if x is not None]
    return sum(v) / len(v) if v else None


def ratio(a: float, b: float) -> float:
    return (a - b) / (a + b) if a + b else 0.0


def decide(rows: list[dict]) -> tuple[str, dict]:
    """rows = the minute rows of one 15-minute window, oldest first. Returns (call, numbers behind it)."""
    if sum(int(r["n"]) >= GOOD_S for r in rows) < MIN_GOOD:
        return "NO CALL", {"why": "not observed"}
    px = num(rows[-1], "close") / num(rows[0], "open") - 1
    oi = [x for x in (num(r, "oi_usd") for r in rows) if x]
    oi_chg = oi[-1] / oi[0] - 1 if len(oi) > 1 else None
    big = ratio(sum(num(r, "big_buy_usd") or 0 for r in rows), sum(num(r, "big_sell_usd") or 0 for r in rows))
    # liquidations are a rolling 5-minute total per row: three readings 5 minutes apart do not overlap
    pick = rows[::-1][::5][:3]
    liq = ratio(sum(num(r, "liq_short_usd") or 0 for r in pick), sum(num(r, "liq_long_usd") or 0 for r in pick))
    taker = avg(rows, "taker_buy")
    votes = {"book": sgn(avg(rows, "imbalance"), BAND["book"]),
             "taker": sgn(None if taker is None else taker - 0.5, BAND["taker"]),
             "big": sgn(big, BAND["big"]),
             "oi": sgn(px, BAND["move"]) if oi_chg is not None and oi_chg > BAND["oi"] else 0,  # new positions confirm the move
             "liq": sgn(liq, BAND["liq"]),  # shorts liquidated = forced buying
             "move": sgn(px, BAND["move"])}  # momentum: assumed, not shown, to continue
    total = sum(votes.values())
    return ("UP" if total >= NEED else "DOWN" if total <= -NEED else "NO CALL"), {"votes": votes, "sum": total, "px": px}


def load(coins: list[str] | None = None) -> dict[str, dict[str, dict]]:
    """coin -> {minute: row} from every recorded day."""
    out: dict[str, dict[str, dict]] = {}
    for path in sorted(FLOW.glob("????-??-??.csv")):
        with open(path, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if not coins or row["coin"] in coins:
                    out.setdefault(row["coin"], {})[row["minute"]] = row
    return out


def window(rows: dict[str, dict], end: datetime) -> list[dict]:
    keys = [(end - timedelta(minutes=k)).strftime(FMT) for k in range(WINDOW, 0, -1)]
    return [rows[k] for k in keys if k in rows]


def quarters(rows: dict[str, dict]):
    first = datetime.strptime(min(rows), FMT) + timedelta(minutes=WINDOW)
    t = first + timedelta(minutes=-first.minute % 15)
    last = datetime.strptime(max(rows), FMT)
    while t <= last + timedelta(minutes=1):
        yield t
        t += timedelta(minutes=15)


def wilson(hits: int, n: int) -> tuple[float, float]:
    if not n:
        return 0.0, 1.0
    p, z = hits / n, 1.96
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return mid - half, mid + half


def score(by_coin: dict[str, dict[str, dict]]) -> dict:
    s = {"windows": 0, "resolved": 0, "calls": 0, "hits": 0, "last_hits": 0, "up_hits": 0}
    for rows in by_coin.values():
        if not rows:
            continue
        for t in quarters(rows):
            s["windows"] += 1
            c0, c1 = rows.get((t - timedelta(minutes=1)).strftime(FMT)), rows.get((t + timedelta(minutes=14)).strftime(FMT))
            call, info = decide(window(rows, t)) if c0 else ("NO CALL", {})
            if not (c0 and c1):
                continue
            s["resolved"] += 1
            if call == "NO CALL":
                continue
            move = num(c1, "close") / num(c0, "close") - 1
            hit = lambda d: d != 0 and (move > FLAT if d > 0 else move < -FLAT)  # noqa: E731  flat counts as a miss
            s["calls"] += 1
            s["hits"] += hit(1 if call == "UP" else -1)
            s["last_hits"] += hit(sgn(info["px"], 1e-12))  # baseline: same direction as the last 15 minutes
            s["up_hits"] += hit(1)  # baseline: always UP
    return s


def report(s: dict) -> str:
    n, h = s["calls"], s["hits"]
    lo, hi = wilson(h, n)
    rate = h / n if n else 0.0
    line = (f"windows {s['resolved']} resolved of {s['windows']}, calls {n} ({n / max(s['resolved'], 1):.0%}), hits {h}, "
            f"hit rate {rate:.0%} [{lo:.0%}-{hi:.0%}] | baselines on the same windows: last-15-min {s['last_hits']}/{n}, always-UP {s['up_hits']}/{n}")
    if n < 100:
        return line + f"\n  not enough calls yet ({n} of 100): no verdict"
    ok = rate >= 0.6 and lo > 0.5 and h > s["last_hits"] and h > s["up_hits"]
    return line + ("\n  PASSES the frozen rule" if ok else "\n  does NOT pass the frozen rule") + " (counts as evidence only on coins not used to write the rule)"


def run(coins: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    while True:
        now = datetime.now(timezone.utc)
        t = (now + timedelta(minutes=15 - now.minute % 15)).replace(second=0, microsecond=0, tzinfo=None)
        time.sleep(max((t.replace(tzinfo=timezone.utc) - now).total_seconds() + 15, 1))  # let the recorder close minute t-1
        by_coin = load(coins)
        for coin in coins:
            call, info = decide(window(by_coin.get(coin, {}), t))
            print(f"{t:%H:%M} UTC {coin} {call} {info}", flush=True)
            path = OUT / "calls.csv"
            with open(path, "a", newline="", encoding="utf-8") as fh:
                csv.writer(fh).writerow([t.strftime(FMT), coin, call, info.get("sum", ""), info.get("px", "")])
        print(report(score(by_coin)), flush=True)


if __name__ == "__main__":
    cmd, names = (sys.argv[1] if len(sys.argv) > 1 else "report"), [a.split("/")[0].upper() for a in sys.argv[2:]]
    if cmd == "run" and names:
        run(names)
    else:
        print(report(score(load(names or None))))
