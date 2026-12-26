"""How news moves prices. Rules in PLAN.md, written first. python research/macro/study.py -> results.json"""
from __future__ import annotations

import json
import math
import re
from bisect import bisect_left
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

HERE = Path(__file__).parent
DATA = HERE / "data"
NY = ZoneInfo("America/New_York")
# group -> (New York clock, names in the record). The order settles days on which two fall on the same minute.
GROUPS = {
    "fomc": ("14:00", ("FOMC Statement",)),
    "cpi": ("08:30", ("Core CPI m/m", "CPI m/m")),
    "jobs": ("08:30", ("Non-Farm Employment Change",)),
    "pce": ("08:30", ("Core PCE Price Index m/m",)),
    "gdp": ("08:30", ("Advance GDP q/q",)),
    "ppi": ("08:30", ("Core PPI m/m", "PPI m/m")),
    "retail": ("08:30", ("Core Retail Sales m/m", "Retail Sales m/m")),
    "ism": ("10:00", ("ISM Manufacturing PMI", "ISM Services PMI")),
    "jolts": ("10:00", ("JOLTS Job Openings",)),
    "minutes": ("14:00", ("FOMC Meeting Minutes",)),
    "claims": ("08:30", ("Unemployment Claims",)),
}
WINDOWS = {"-60..-30": (-60, -30), "-30..0": (-30, 0), "0..5": (0, 5), "5..30": (5, 30), "0..30": (0, 30), "30..60": (30, 60),
           "60..120": (60, 120), "120..240": (120, 240), "240..1440": (240, 1440)}
HOT = ("cpi", "jobs", "pce", "ppi", "retail")
MAIN, ALPHA = "0..30", 0.05 / len(GROUPS)


def number(text: str) -> float | None:
    m = re.fullmatch(r"\s*(-?[\d.]+)\s*([%KMB]?)\s*", text or "")
    return float(m[1]) * {"K": 1e3, "M": 1e6, "B": 1e9}.get(m[2], 1) if m else None


def stamp(day: str, clock: str) -> float:
    """New York day and clock to UTC seconds; the zone knows summer time."""
    return datetime.fromisoformat(f"{day}T{clock}").replace(tzinfo=NY).timestamp()


def events(rows: list) -> dict[str, dict[str, float | None]]:
    """group -> day -> surprise (actual less forecast; None when unknown or exactly met). One group per minute of a day."""
    by_day: dict[str, dict[str, list]] = {}
    for day, name, _impact, actual, forecast, _prev in rows:
        by_day.setdefault(day, {})[name] = [actual, forecast]
    out = {g: {} for g in GROUPS}
    for day, names in by_day.items():
        taken = set()
        for g, (clock, wanted) in GROUPS.items():
            have = [n for n in wanted if n in names]
            if not have or clock in taken:
                continue
            taken.add(clock)
            s = None
            for n in have:
                a, f = (number(x) for x in names[n])
                if a is not None and f is not None and a != f:
                    s = a - f
                    break
            out[g][day] = s
    return out


class Prices:
    def __init__(self, a: np.ndarray):
        self.t, self.o, self.h, self.l, self.c = a.T

    def cut(self, start: float, end: float):
        """Candles that open in [start, end), or None when one is missing."""
        i, j = bisect_left(self.t, start), bisect_left(self.t, end)
        return (i, j) if j - i == round((end - start) / 300) and j > i else None

    def move(self, t: float, w: tuple[int, int]) -> float | None:
        k = self.cut(t + w[0] * 60, t + w[1] * 60)
        return float(np.log(self.h[k[0]:k[1]].max() / self.l[k[0]:k[1]].min())) if k else None

    def ret(self, t: float, w: tuple[int, int]) -> float | None:
        k = self.cut(t + w[0] * 60, t + w[1] * 60)
        return float(math.log(self.c[k[1] - 1] / self.o[k[0]])) if k else None


def ordinary(day: str, clock: str, busy: list[float]) -> list[float]:
    """The same New York clock time 1 to 4 weeks before and after, on days without news within four hours."""
    d, out = date.fromisoformat(day), []
    for k in (-28, -21, -14, -7, 7, 14, 21, 28):
        t = stamp((d + timedelta(days=k)).isoformat(), clock)
        i = bisect_left(busy, t - 4 * 3600)
        if i == len(busy) or busy[i] > t + 4 * 3600:
            out.append(t)
    return out


def ratios(p: Prices, days: list[str], clock: str, busy: list[float], w) -> list[tuple[str, float, float, float]]:
    """(day, ratio, move, the ordinary move)"""
    out = []
    for day in sorted(days):
        m = p.move(stamp(day, clock), w)
        base = [x for x in (p.move(t, w) for t in ordinary(day, clock, busy)) if x is not None]
        if m is not None and len(base) >= 3 and np.median(base) > 0:
            out.append((day, m / float(np.median(base)), m, float(np.median(base))))
    return out


def interval(x: np.ndarray, alpha: float, n: int = 10_000, seed: int = 6) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    med = np.concatenate([np.median(x[rng.integers(0, len(x), (1000, len(x)))], axis=1) for _ in range(n // 1000)])
    return float(np.quantile(med, alpha / 2)), float(np.quantile(med, 1 - alpha / 2))


def wilson(k: int, n: int, z: float = 2.576) -> tuple[float, float]:
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / 2 / n) / d, z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / d
    return mid - half, mid + half


def summary(r: list, alpha: float) -> dict:
    if len(r) < 20:
        return {"n": len(r), "verdict": "too few", **({"ratio": round(float(np.median([x[1] for x in r])), 2)} if r else {})}
    x = np.array([v[1] for v in r])
    lo, hi = interval(x, alpha)
    halves = [float(np.median(h)) for h in np.array_split(x, 2)]
    same = all(h > 1 for h in halves) or all(h < 1 for h in halves)
    return {"n": len(x), "ratio": round(float(np.median(x)), 2), "low": round(lo, 2), "high": round(hi, 2), "halves": [round(h, 2) for h in halves],
            "move_pct": round(100 * float(np.median([v[2] for v in r])), 3), "ordinary_pct": round(100 * float(np.median([v[3] for v in r])), 3),
            "verdict": "shown" if (lo > 1 or hi < 1) and same else "not shown"}


def share(hits: list[bool]) -> dict:
    n = len(hits)
    if n < 20:
        return {"n": n, "verdict": "too few"}
    lo, hi = wilson(sum(hits), n)
    a, b = hits[: n // 2], hits[n // 2:]
    ha, hb = sum(a) / len(a), sum(b) / len(b)
    return {"n": n, "share": round(sum(hits) / n, 3), "low": round(lo, 3), "high": round(hi, 3), "halves": [round(ha, 2), round(hb, 2)],
            "verdict": "shown" if (lo > .5 and min(ha, hb) > .5) or (hi < .5 and max(ha, hb) < .5) else "not shown"}


def direction(p: Prices, surprises: dict[str, float | None], clock: str, w) -> dict:
    hits = []
    for day, s in sorted(surprises.items()):
        r = p.ret(stamp(day, clock), w) if s else None
        if r:
            hits.append((s > 0) == (r < 0))
    return share(hits)


def turns(p: Prices, days, clock: str) -> dict:
    hits = []
    for day in sorted(days):
        a, b = p.ret(stamp(day, clock), (0, 5)), p.ret(stamp(day, clock), (5, 60))
        if a and b:
            hits.append((a > 0) != (b > 0))
    return share(hits)


def run() -> dict:
    ev = events(json.loads((DATA / "days.json").read_text(encoding="utf-8")))
    fresh = json.loads((DATA / "fresh.json").read_text(encoding="utf-8"))
    fresh = {g: [d for d in v if "2025-04-08" <= d <= "2026-10-31"] for g, v in fresh.items()}
    busy = sorted(stamp(d, GROUPS[g][0]) for g in GROUPS if g != "claims" for d in ev[g])
    busy_fresh = sorted(stamp(d, GROUPS[g][0]) for g, v in fresh.items() for d in v)
    out = {"moves": {}, "fresh": {}, "direction": {}, "turns": {}, "over_1pct": {}}
    for coin in ("BTCUSDT", "ETHUSDT", "SOLUSDT", "EURUSDT"):
        p = Prices(np.load(DATA / f"{coin}.npy"))
        out["moves"][coin] = {g: {w: summary(ratios(p, list(ev[g]), GROUPS[g][0], busy, k), ALPHA if (coin, w) == ("BTCUSDT", MAIN) else .05)
                                  for w, k in WINDOWS.items()} for g in GROUPS}
        out["fresh"][coin] = {g: {w: summary(ratios(p, v, GROUPS[g][0], busy_fresh, WINDOWS[w]), .05) for w in ("-30..0", MAIN, "30..60")} for g, v in fresh.items()}
        out["direction"][coin] = {g: {str(w): direction(p, ev[g], GROUPS[g][0], w) for w in ((0, 30), (30, 240))} for g in HOT}
        out["turns"][coin] = {g: turns(p, ev[g], GROUPS[g][0]) for g in ("fomc", "cpi", "jobs")}
        for g in ("fomc", "cpi", "jobs"):
            r = ratios(p, list(ev[g]), GROUPS[g][0], busy, WINDOWS[MAIN])
            out["over_1pct"].setdefault(coin, {})[g] = {"news": round(float(np.mean([x[2] > .01 for x in r])), 2), "ordinary": round(float(np.mean([x[3] > .01 for x in r])), 2)} if r else None
    return out


if __name__ == "__main__":
    res = run()
    (HERE / "results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for coin in res["moves"]:
        print("==", coin)
        for g, ws in res["moves"][coin].items():
            print(f"{g:8}", " ".join(f"{w}:{v.get('ratio', '-')}{'*' if v['verdict'] == 'shown' else ''}" for w, v in ws.items()), "| n", ws[MAIN]["n"], ws[MAIN].get("low"), ws[MAIN].get("high"), ws[MAIN].get("halves"), ws[MAIN].get("move_pct"), "vs", ws[MAIN].get("ordinary_pct"))
        print(" fresh", {g: {w: (x["n"], x.get("ratio"), x["verdict"]) for w, x in v.items()} for g, v in res["fresh"][coin].items()})
        print(" direction", {g: {w: (x["n"], x.get("share"), x["verdict"]) for w, x in v.items()} for g, v in res["direction"][coin].items()})
        print(" turns", {g: (x["n"], x.get("share"), x["verdict"]) for g, x in res["turns"][coin].items()}, "over 1 %", res["over_1pct"][coin])
