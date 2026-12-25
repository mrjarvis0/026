"""How much of the fall comes after the public alert of a hack? Rules: PLAN.md.

    python research/incidents/study.py events     picks the events -> data/research/incidents/events.json (no price is read)
    python research/incidents/study.py            after fetch.py prices: writes results.json
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from agents.A003_DeFi_Flow_Intelligence.normalization import incidents as inc  # noqa: E402

DATA = ROOT / "data" / "research" / "incidents"
HOUR, WEEK = 3_600_000, 7 * 86_400_000
AFTER = (1, 4, 24, 72, 168)
MIN_USD, MIN_EVENTS, LEVEL = 1_000_000, 30, 0.05 / len(AFTER)


def read(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def pick(rows: list[dict], book: dict) -> list[dict]:
    out, last = [], {}
    for r in sorted((r for r in rows if r["alert_ms"] and (r["usd"] or 0) >= MIN_USD), key=lambda r: r["alert_ms"]):
        coin = inc.coin(r["name"], book)
        if coin is None or r["alert_ms"] - last.get(coin, 0) < WEEK:
            continue
        last[coin] = r["alert_ms"]
        first = (r["alert_ms"] // HOUR + 1) * HOUR  # the first full hour after the alert
        out.append({"name": r["name"], "coin": coin, "day": r["day"], "usd": r["usd"], "alert_ms": r["alert_ms"], "first": first,
                    "start": first - 24 * HOUR, "bridge": r["bridge"]})
    return out


def moves(e: dict, coin: list, btc: list) -> dict | None:
    """Percent, less Bitcoin's: `before` = the 24 h up to the first full hour, then each span of AFTER from there."""
    a, b = dict(map(tuple, coin)), dict(map(tuple, btc))
    f = e["first"]
    if any(t not in x for x in (a, b) for t in (f - 24 * HOUR, f, *(f + h * HOUR for h in AFTER))):
        return None
    rel = lambda s, t: ((a[t] / a[s]) - (b[t] / b[s])) * 100  # noqa: E731
    return {"before": rel(f - 24 * HOUR, f), **{f"after_{h}h": rel(f, f + h * HOUR) for h in AFTER}}


def interval(x: np.ndarray, weeks: np.ndarray, rng, level: float = LEVEL, draws: int = 20000) -> tuple[float, float]:
    _, w = np.unique(weeks, return_inverse=True)
    s, c = np.bincount(w, x), np.bincount(w)
    p = rng.integers(0, len(c), (draws, len(c)))
    return tuple(np.quantile(s[p].sum(1) / c[p].sum(1), [level / 2, 1 - level / 2]))


def judge(events: list[dict]) -> dict:
    rng, out = np.random.default_rng(3), {"events": len(events)}
    when = np.array([e["alert_ms"] for e in events])
    half = when <= np.median(when)
    for k in ("before", *(f"after_{h}h" for h in AFTER)):
        x = np.array([e[k] for e in events])
        lo, hi = interval(x, when // WEEK, rng)
        halves = [float(x[half].mean()), float(x[~half].mean())]
        out[k] = {"mean": float(x.mean()), "median": float(np.median(x)), "low": float(lo), "high": float(hi), "halves": halves,
                  "fell": float((x < 0).mean()),
                  "verdict": "too few" if len(events) < MIN_EVENTS else "proven" if (lo > 0 or hi < 0) and halves[0] * halves[1] > 0 else "not proven"}
    return out


def main() -> None:
    if sys.argv[1:] == ["events"]:
        got = pick(read("slowmist.json"), read("book.json"))
        (DATA / "events.json").write_text(json.dumps(got, ensure_ascii=False), encoding="utf-8")
        return print(len(got), "events with a coin, an alert time and 1 million USD or more")
    windows = {(s, t): c for s, t, c in read("prices.json")}
    events, lost = [], []
    for e in read("events.json"):
        m = moves(e, windows[(e["coin"] + "USDT", e["start"])], windows[("BTCUSDT", e["start"])])
        events.append({**e, **m}) if m else lost.append(e["name"])
    out = judge(events)
    out["without_prices"] = lost
    out["list"] = [{"day": datetime.fromtimestamp(e["alert_ms"] / 1000, timezone.utc).isoformat()[:16], "name": e["name"], "coin": e["coin"],
                    "usd": e["usd"], **{k: round(e[k], 1) for k in ("before", *(f"after_{h}h" for h in AFTER))}} for e in events]
    (Path(__file__).parent / "results.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "list"}, indent=1))
    for e in out["list"]:
        print(e)


if __name__ == "__main__":
    main()
