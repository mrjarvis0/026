"""Find the booms: pumps and dumps that were big for their timeframe AND unusual for the market then.

This is a look back (hindsight is fine for listing what happened). Nothing here predicts.

A boom starts at a candle close and ends at the extreme reached within `window` candles. It counts when
the move is at least `floor` and at least `k` times what recent volatility would give over that many
candles. Overlapping candidates of one timeframe: the largest wins.
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path(__file__).resolve().parent / "data" / "raw"
# timeframe: (window candles, smallest move, volatility multiple, minutes per candle)
RULES = {
    "1m": (5, 0.010, 6.0, 1), "5m": (6, 0.015, 5.0, 5), "15m": (8, 0.025, 4.0, 15),
    "1h": (8, 0.040, 3.5, 60), "4h": (6, 0.060, 3.0, 240), "1d": (3, 0.100, 2.0, 1440),
}
LOOKBACK = {"1d": 30}  # candles for "recent" volatility; 480 elsewhere
FAST = ("1m", "5m", "15m", "1h")


def load(symbol: str, tf: str, root: Path = RAW) -> pd.DataFrame:
    frames = []
    for path in sorted(root.glob(f"spot/*/klines/{symbol}/{tf}/*.zip")):
        with zipfile.ZipFile(path) as z:
            frames.append(pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), header=None, usecols=[0, 1, 2, 3, 4, 5, 9]))
    df = pd.concat(frames, ignore_index=True)
    df.columns = ["t", "open", "high", "low", "close", "volume", "taker_buy"]
    t = df.t.where(df.t < 10**14, df.t // 1000)  # microseconds since 2025, milliseconds before
    df.index = pd.to_datetime(t, unit="ms", utc=True)
    return df.drop(columns="t")[~df.index.duplicated()].sort_index()


def find(df: pd.DataFrame, tf: str) -> list[dict]:
    window, floor, k, minutes = RULES[tf]
    look = LOOKBACK.get(tf, 480)
    close, high, low = (df[c].to_numpy(float) for c in ("close", "high", "low"))
    sigma = np.log(df.close).diff().rolling(look, min_periods=min(look, 100 if tf != "1d" else 20)).std().to_numpy()
    typical_volume = df.volume.rolling(look, min_periods=20).median().to_numpy()
    n = len(df)
    at = df.index.values.astype("datetime64[m]").astype(np.int64)  # minutes, to see holes in the data
    best = []  # (|move|, start, end, move)
    for step in range(1, window + 1):
        for sign, series in ((1, high), (-1, low)):
            move = np.full(n, np.nan)
            move[: n - step] = series[step:] / close[: n - step] - 1
            unbroken = np.zeros(n, dtype=bool)  # every candle between start and end was observed
            unbroken[: n - step] = at[step:] - at[: n - step] == step * minutes
            ok = unbroken & (sign * move >= floor) & (sign * move >= k * sigma * np.sqrt(step))
            for i in np.flatnonzero(ok):
                best.append((abs(move[i]), int(i), int(i + step), float(move[i])))
    taken = np.zeros(n, dtype=bool)
    out = []
    for _, i, j, move in sorted(best, key=lambda b: (-b[0], b[2] - b[1])):
        if taken[i + 1: j + 1].any():
            continue
        # the onset: the latest candle from which 90 % of the move was still ahead
        extreme = high[j] if move > 0 else low[j]
        for later in range(j - 1, i, -1):
            kept = float(extreme / close[later] - 1)
            # never trim a boom below the rule it had to meet
            if kept / move >= 0.9 and abs(kept) >= floor and abs(kept) >= k * sigma[later] * np.sqrt(j - later):
                i, move = later, kept
                break
        taken[i + 1: j + 1] = True  # what the boom finally covers, after the onset was moved
        part = df.iloc[i + 1: j + 1]
        bodies = np.diff(close[i: j + 1]) / close[i: j]
        largest = float(bodies.max() if move > 0 else -bodies.min())
        out.append({
            "timeframe": tf,
            "direction": "PUMP" if move > 0 else "DUMP",
            "start_utc": df.index[i],          # the candle whose close the move starts from
            "end_utc": df.index[j],            # the candle that reached the extreme
            "duration_min": (j - i) * minutes,
            "price_start": float(f"{close[i]:.10g}"),  # significant digits: cheap coins keep theirs
            "price_extreme": float(f"{(high[j] if move > 0 else low[j]):.10g}"),
            "move_pct": round(move * 100, 2),
            "biggest_candle_pct": round(largest * 100 * (1 if move > 0 else -1), 2),
            "sudden": "yes" if largest >= 0.5 * abs(move) else "no",
            "times_usual": round(abs(move) / (sigma[i] * np.sqrt(j - i)), 1),
            "volume_x": round(float(part.volume.mean() / typical_volume[i]), 1),
            "taker_buy_pct": round(float(part.taker_buy.sum() / part.volume.sum() * 100), 1),
        })
    return sorted(out, key=lambda e: e["start_utc"])


def cluster(found: list[dict], gap: str = "60min") -> list[dict]:
    """One real move shows up on several timeframes: join same-direction booms that overlap or are
    within `gap`. The biggest one describes the event."""
    gap = pd.Timedelta(gap)
    groups: list[list[dict]] = []
    ends: list[pd.Timestamp] = []
    for e in sorted(found, key=lambda e: e["start_utc"]):
        for i, g in enumerate(groups):
            if g[0]["direction"] == e["direction"] and e["start_utc"] <= ends[i] + gap:
                g.append(e)
                ends[i] = max(ends[i], e["end_utc"])
                break
        else:
            groups.append([e])
            ends.append(e["end_utc"])
    order = list(RULES)
    out = []
    for g in sorted(groups, key=lambda g: (max(g, key=lambda e: abs(e["move_pct"]))["start_utc"],
                                           g[0]["direction"] != "PUMP")):
        lead = max(g, key=lambda e: abs(e["move_pct"]))
        # start_utc / end_utc stay the LEAD's: they belong to the move %, prices and duration shown
        out.append({**lead, "id": f"E{len(out) + 1:03d}",
                    "first_seen_utc": min(e["start_utc"] for e in g), "last_seen_utc": max(e["end_utc"] for e in g),
                    "timeframes": ", ".join(sorted({e["timeframe"] for e in g}, key=order.index))})
    return out
