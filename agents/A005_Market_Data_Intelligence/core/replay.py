"""Measure DET-MKT-BURST-01 on historical 1 s klines (zips from data.binance.vision; no network here).

Label, fixed before looking at any result: a burst is a *hit* when the realised volatility of the
60 s after it is above the 95th percentile of that symbol's 60 s volatility over the preceding hour.
The *base rate* is how often that is true at any second; a detector is only worth something above it.

Two scores are compared: the live one (mean / stdev z) and a median / MAD z. Thresholds are chosen on
the earlier days and judged once on the later ones. THIN is not measured here: no public spot order-book
history was found.
"""
from __future__ import annotations

import bisect
import io
import math
import statistics
import zipfile
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

from .events import EventDetector

WINDOW, RECENT = 300, 5           # as features.volume_stats
AHEAD = 60                        # seconds judged after a burst
TRAIL = 3600                      # seconds the 95th percentile is taken over
MIN_EVENTS = 30                   # fewer than this and no verdict is given
THRESHOLDS = (3.0, 5.0, 8.0, 12.0, 20.0)
HOLDOUT_SHARE = 0.3


def read_klines(paths) -> Iterator[dict]:
    """Rows as the live feed's kline dicts. Spot files use microseconds from 2025, milliseconds before."""
    for path in paths:
        with zipfile.ZipFile(path) as z, z.open(z.namelist()[0]) as raw:
            for line in io.TextIOWrapper(raw, encoding="utf-8"):
                col = line.rstrip("\n").split(",")
                if not col[0].isdigit():
                    continue
                t = int(col[0])
                yield {"t": t // 1000 if t >= 10**14 else t,
                       "o": col[1], "h": col[2], "l": col[3], "c": col[4], "v": col[5], "V": col[9]}


class RollingZ:
    """(mean/stdev z, median/MAD z) of the last RECENT volumes against the WINDOW before them, kept
    incrementally (recomputing 300 values every second is far too slow for months of data)."""

    def __init__(self):
        self.all: deque[float] = deque()
        self.hist_sorted: list[float] = []
        self.total = self.squares = 0.0
        self.added = 0

    def add(self, volume: float) -> tuple[float | None, float | None]:
        self.all.append(volume)
        n_hist = WINDOW - RECENT
        if len(self.all) > RECENT:  # the value that just left "recent" joins the history
            v = self.all[-RECENT - 1]
            self.total += v
            self.squares += v * v
            bisect.insort(self.hist_sorted, v)
        if len(self.all) > WINDOW:
            old = self.all.popleft()
            self.total -= old
            self.squares -= old * old
            del self.hist_sorted[bisect.bisect_left(self.hist_sorted, old)]
        if len(self.all) < WINDOW:
            return None, None
        self.added += 1
        if self.added % 5000 == 0:  # shed float drift from a long run of add/subtract
            hist = [self.all[i] for i in range(n_hist)]
            self.total, self.squares = math.fsum(hist), math.fsum(v * v for v in hist)
        mean = self.total / n_hist
        sd = math.sqrt(max(self.squares / n_hist - mean * mean, 0.0))
        now = sum(self.all[-i] for i in range(1, RECENT + 1)) / RECENT
        std = (now - mean) / sd if sd > 1e-6 * max(mean, 1e-12) else None
        med = self.hist_sorted[n_hist // 2]
        mad = statistics.median_low(abs(v - med) for v in self.hist_sorted)
        robust = (now - med) / (1.4826 * mad) if mad > 0 else None
        return std, robust


def _outcomes(closes: list[float | None]) -> tuple[list[bool | None], float]:
    """outcome[t]: is the volatility of (t, t+AHEAD] above the trailing-hour 95th percentile at t?
    None where either side was not fully observed. Also returns the base rate."""
    vol: list[float | None] = [None] * len(closes)
    window: deque[float] = deque()
    total = squares = 0.0
    previous = None
    for i, close in enumerate(closes):
        if close is None or previous is None or previous <= 0 or close <= 0:
            window.clear()
            total = squares = 0.0
        else:
            r = math.log(close / previous)
            window.append(r)
            total += r
            squares += r * r
            if len(window) > AHEAD:
                old = window.popleft()
                total -= old
                squares -= old * old
            if len(window) == AHEAD:
                vol[i] = math.sqrt(max(squares / AHEAD - (total / AHEAD) ** 2, 0.0))
        previous = close
    out: list[bool | None] = [None] * len(closes)
    trailing: deque[float] = deque()
    ordered: list[float] = []
    hits = known = 0
    for i, now in enumerate(vol):
        if now is not None:
            trailing.append(now)
            bisect.insort(ordered, now)
            if len(trailing) > TRAIL:
                del ordered[bisect.bisect_left(ordered, trailing.popleft())]
        after = vol[i + AHEAD] if i + AHEAD < len(vol) else None
        if len(ordered) >= TRAIL // 2 and after is not None:
            out[i] = after > ordered[int(0.95 * (len(ordered) - 1))]
            known += 1
            hits += out[i]
    return out, hits / known if known else 0.0


def _run_symbol(paths, thresholds) -> dict:
    """Events and outcomes for one symbol over a run of files, for both scores and every threshold."""
    rolling = RollingZ()
    detectors = {(kind, t): EventDetector(burst_z=t) for kind in ("std", "robust") for t in thresholds}
    fired: dict[tuple[str, float], list[int]] = {k: [] for k in detectors}
    closes: list[float | None] = []
    start = last = None
    for bar in read_klines(paths):
        sec = bar["t"] // 1000
        if last is not None and sec <= last:
            continue
        if last is not None and sec - last > 1:  # not observed: restart the window, as the daemon does
            closes.extend([None] * (sec - last - 1))
            rolling = RollingZ()
        if start is None:
            start = sec
        last = sec
        closes.append(float(bar["c"]))
        std, robust = rolling.add(float(bar["v"]))
        at = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=sec)
        for (kind, threshold), det in detectors.items():
            row = {"volume_burst_z": std if kind == "std" else robust}
            if det.detect("x", row, at):
                fired[(kind, threshold)].append(sec - start)
    outcomes, base = _outcomes(closes)
    result: dict = {"std": {}, "robust": {}, "seconds": len(closes)}
    for (kind, threshold), idx in fired.items():
        judged = [outcomes[i] for i in idx if outcomes[i] is not None]
        result[kind][str(threshold)] = _score(len(judged), sum(judged), base, len(closes))
    return result


def _score(events: int, hits: int, base: float, seconds: int) -> dict:
    rate = hits / events if events else None
    return {"events": events, "hits": hits, "hit_rate": rate, "base_rate": base,
            "lift": rate / base if events and base else None,
            "per_day": events / (seconds / 86400) if seconds else None, "seconds": seconds}


def _pool(runs: list[dict], kind: str, threshold: float) -> dict:
    rows = [r[kind][str(threshold)] for r in runs]
    events, hits = sum(r["events"] for r in rows), sum(r["hits"] for r in rows)
    seconds = sum(r["seconds"] for r in rows)
    base = sum(r["base_rate"] * r["seconds"] for r in rows) / seconds if seconds else 0.0
    return _score(events, hits, base, seconds)


def _beats_base(row: dict) -> bool:
    """The hit rate's 95 % Wilson lower bound is above the base rate."""
    n, p, z = row["events"], row["hit_rate"], 1.96
    low = (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)
    return low > row["base_rate"]


def evaluate(data_dir: Path, thresholds: tuple[float, ...] = THRESHOLDS) -> dict:
    """Zips named `<SYMBOL>-1s-<date>.zip`. Per symbol the last 30 % of files (at least one, when there
    are two or more) are held out."""
    by_symbol: dict[str, list[Path]] = {}
    for path in sorted(Path(data_dir).glob("*-1s-*.zip")):
        by_symbol.setdefault(path.name.split("-1s-")[0], []).append(path)
    train, hold, symbols, held = [], [], {}, []
    for symbol, paths in by_symbol.items():
        cut = len(paths) - max(1, round(len(paths) * HOLDOUT_SHARE)) if len(paths) > 1 else len(paths)
        run = _run_symbol(paths[:cut], thresholds)
        train.append(run)
        symbols[symbol] = run
        if paths[cut:]:
            hold.append(_run_symbol(paths[cut:], thresholds))
            held += [p.name for p in paths[cut:]]
    verdict = {}
    for kind in ("std", "robust"):
        pooled = {t: _pool(train, kind, t) for t in thresholds} if train else {}
        usable = {t: r for t, r in pooled.items() if r["events"] >= MIN_EVENTS and r["lift"] is not None}
        if not usable:
            verdict[kind] = {"status": "not enough events", "threshold": None, "holdout": None}
            continue
        best = max(usable, key=lambda t: usable[t]["lift"])
        out = {"threshold": best, "train": usable[best], "holdout": _pool(hold, kind, best) if hold else None}
        if out["holdout"] is None or out["holdout"]["events"] < MIN_EVENTS:
            out["status"] = "not enough events"
        else:
            out["status"] = ("beats base rate on holdout" if _beats_base(out["holdout"])
                             else "no edge on holdout")
        verdict[kind] = out
    return {"symbols": symbols, "holdout_files": held, "verdict": verdict}
