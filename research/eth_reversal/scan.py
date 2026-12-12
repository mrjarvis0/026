"""Find "girke palatna" moments live and record what happened next. Records only; never trades.
    python research/eth_reversal/scan.py [folder]     (default data/eth_reversal/)"""
from __future__ import annotations

import gzip
import json
import sys
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from strategy import hold_trades, signals  # noqa: E402

DATA = Path(__file__).resolve().parents[2] / "data" / "eth_reversal"
API = "https://api.binance.com/api/v3/klines?symbol=ETHUSDT&interval={i}&limit={n}"
INFO_DROP, TEST_DROP, VOLUME, HOLD, STOP = 0.02, 0.04, 2, 96, 0.05      # PREREG_FORWARD.md


def fetch(interval: str, n: int) -> pd.DataFrame:
    request = urllib.request.Request(API.format(i=interval, n=n), headers={"Accept-Encoding": "gzip"})
    with urllib.request.urlopen(request, timeout=60) as reply:
        raw = reply.read()
        rows = json.loads(gzip.decompress(raw) if reply.headers.get("Content-Encoding") == "gzip" else raw)
    df = pd.DataFrame({"time": pd.to_datetime([r[0] for r in rows], unit="ms", utc=True)})
    for i, name in enumerate(("open", "high", "low", "close", "volume"), 1):
        df[name] = [float(r[i]) for r in rows]
    return df.iloc[:-1]                                                   # the last bar is still forming


def find(df: pd.DataFrame, is_up) -> list[dict]:
    """Every 2 %+ shape in `df`; `qualifies` marks the ones the frozen forward rule would have traded."""
    strict = set(signals(df, TEST_DROP, VOLUME, "green").tolist())
    out = []
    for i in signals(df, INFO_DROP, VOLUME, "green"):
        at = df["time"].iat[i]
        up = bool(is_up(at))
        drop = 1 - df["close"].iat[i] / df["high"].iloc[max(0, i - 11):i + 1].max()
        out.append({"time": at.isoformat(), "drop": round(float(drop), 4), "daily_up": up,
                    "qualifies": int(i) in strict and not up})
    return out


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
    return {**record, "entry": t["entry"], "exit": t["exit"], "exit_reason": t["reason"],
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
    for s in find(df, is_up):
        known.setdefault(s["time"], s)
    records = [resolve(r, df) for r in (known[k] for k in sorted(known))]
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    print(f"[eth-reversal] {len(records)} moments on record; {sum(r['qualifies'] for r in records)} meet the test rule")
    for r in records[-6:]:
        result = f"{100 * r['outcome_net']:+.2f}% ({r['exit_reason']})" if "outcome_net" in r else "open"
        print(f"  {r['time'][:16]}Z  drop {100 * r['drop']:.1f}%  daily {'up' if r['daily_up'] else 'down'}  "
              f"{'TEST' if r['qualifies'] else 'info'}  {result}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DATA)
