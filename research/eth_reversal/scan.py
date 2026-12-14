"""Find "girke palatna" moments live and record what happened next. Records only; never trades.
    python research/eth_reversal/scan.py [folder]     (default data/eth_reversal/)"""
from __future__ import annotations

import gzip
import json
import os
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from strategy import hold_trades, signals  # noqa: E402

DATA = Path(__file__).resolve().parents[2] / "data" / "eth_reversal"
API = "https://api.binance.com/api/v3/klines?symbol=ETHUSDT&interval={i}&limit={n}"
INFO_DROP, TEST_DROP, VOLUME, HOLD, STOP = 0.02, 0.04, 2, 96, 0.05      # PREREG_FORWARD.md
FREEZE = pd.Timestamp("2026-12-13", tz="UTC")     # only signals from here on are evidence
WARMUP = 128                                      # bars before a window's first trustworthy signal
SAME_EVENT = pd.Timedelta(hours=4)
NEEDED = 30


def fetch(interval: str, n: int, start: int | None = None) -> pd.DataFrame:
    url = API.format(i=interval, n=n) + (f"&startTime={start}" if start is not None else "")
    request = urllib.request.Request(url, headers={"Accept-Encoding": "gzip"})
    with urllib.request.urlopen(request, timeout=60) as reply:
        raw = reply.read()
        rows = json.loads(gzip.decompress(raw) if reply.headers.get("Content-Encoding") == "gzip" else raw)
    df = pd.DataFrame({"time": pd.to_datetime([r[0] for r in rows], unit="ms", utc=True)})
    for i, name in enumerate(("open", "high", "low", "close", "volume"), 1):
        df[name] = [float(r[i]) for r in rows]
    return df.iloc[:-1]                                                   # the last bar is still forming


def find(df: pd.DataFrame, is_up) -> list[dict]:
    """Every 2 %+ shape in `df`; `qualifies` marks the ones the frozen forward rule would have traded.
    The 4 % rule keeps its own 4 h spacing (as in the backtest): a smaller fall just before must not hide it."""
    strict = set(signals(df, TEST_DROP, VOLUME, "green").tolist())
    out = []
    for i in sorted(strict | set(signals(df, INFO_DROP, VOLUME, "green").tolist())):
        if i < WARMUP:
            continue
        at = df["time"].iat[i]
        up = bool(is_up(at))
        drop = 1 - df["close"].iat[i] / df["high"].iloc[max(0, i - 11):i + 1].max()
        out.append({"time": at.isoformat(), "drop": round(float(drop), 4), "daily_up": up,
                    "qualifies": i in strict and not up and at >= FREEZE})
    return out


def merge(known: dict, found: list[dict]) -> dict:
    """Add new moments. The window moves between runs, so one event may be seen at two nearby bars: keep the
    first. A record that counts as evidence is only ever displaced by another one that counts."""
    known = dict(known)
    for s in sorted(found, key=lambda r: r["time"]):
        at = pd.Timestamp(s["time"])
        near = any(abs(at - pd.Timestamp(r["time"])) < SAME_EVENT and (r["qualifies"] or not s["qualifies"])
                   for r in known.values())
        if s["time"] not in known and not near:
            known[s["time"]] = s
    return known


def verdict(records: list[dict]) -> dict:
    """PREREG_FORWARD.md: one position at a time; after 30 trades, mean > 0 AND the month-block 95 % low > 0."""
    months, free_at, n = {}, None, 0
    for r in sorted((r for r in records if r.get("qualifies") and "outcome_net" in r), key=lambda r: r["time"]):
        at = pd.Timestamp(r["time"])
        if free_at is not None and at < free_at:
            continue
        free_at = at + pd.Timedelta(minutes=15 * r.get("bars", HOLD))
        months.setdefault(at.strftime("%Y-%m"), []).append(r["outcome_net"])
        n += 1
    out = {"trades": n, "mean": None, "low": None, "verdict": f"not enough ({n}/{NEEDED})"}
    if n:
        blocks = list(months.values())
        out["mean"] = float(np.mean(np.concatenate(blocks)))
    if n >= NEEDED:
        rng = np.random.default_rng(0)
        means = [np.mean(np.concatenate([blocks[i] for i in rng.integers(0, len(blocks), len(blocks))]))
                 for _ in range(3000)]
        out["low"] = float(np.percentile(means, 2.5))
        out["verdict"] = "PASS" if out["mean"] > 0 and out["low"] > 0 else "FAIL"
    return out


def save(path: Path, records: list[dict]) -> None:
    """Atomic: this file is the only clean evidence, a crash mid-write must not cost it."""
    tmp = path.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    os.replace(tmp, path)


def resolve(record: dict, df: pd.DataFrame) -> dict:
    """Add the 24 h result once enough bars exist; a resolved record is never changed."""
    if "outcome_net" in record:
        return record
    where = df.index[df["time"] == pd.Timestamp(record["time"])]
    if not len(where):
        return record
    trade = hold_trades(df, [int(df.index.get_loc(where[0]))], H=HOLD, stop=STOP)
    if not trade:
        return record
    t = trade[0]
    return {**record, "entry": t["entry"], "exit": t["exit"], "exit_reason": t["reason"], "bars": t["bars"],
            "outcome_net": round(t["net"], 5)}


def main(folder: Path) -> None:
    df = fetch("15m", 1000)
    daily = fetch("1d", 120)
    daily_up = (daily.set_index("time")["close"] > daily.set_index("time")["close"].rolling(50).mean())

    def is_up(at):                                                        # the last COMPLETED day
        done = daily_up[daily_up.index < at.floor("D")]
        return bool(done.iloc[-1]) if len(done) else False

    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "signals.jsonl"
    known = {}
    if path.exists():
        known = {r["time"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}
    records = []
    for _, r in sorted(merge(known, find(df, is_up)).items()):
        at = pd.Timestamp(r["time"])
        window = df
        if "outcome_net" not in r and at < df["time"].iat[0]:          # the app was off: read that day again
            window = fetch("15m", 200, start=int(at.timestamp() * 1000))
        records.append(resolve(r, window))
    save(path, records)
    print(f"[eth-reversal] {len(records)} moments on record; {sum(r['qualifies'] for r in records)} meet the test rule")
    for r in records[-6:]:
        result = f"{100 * r['outcome_net']:+.2f}% ({r['exit_reason']})" if "outcome_net" in r else "open"
        print(f"  {r['time'][:16]}Z  drop {100 * r['drop']:.1f}%  daily {'up' if r['daily_up'] else 'down'}  "
              f"{'TEST' if r['qualifies'] else 'info'}  {result}")
    v = verdict(records)
    mean = "" if v["mean"] is None else f", mean so far {100 * v['mean']:+.2f}% a trade"
    print(f"  forward test: {v['verdict']}{mean}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DATA)
