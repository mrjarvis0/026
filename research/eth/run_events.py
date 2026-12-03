"""Find every boom on every timeframe, join them into market events, attach context, save CSVs.

    python run_events.py        -> data/out/booms.csv, data/out/events.csv, prints a summary
"""
from pathlib import Path

import pandas as pd

import context
import events

OUT = Path(__file__).resolve().parent / "data" / "out"
START = pd.Timestamp("2025-12-01", tz="UTC")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    found, coverage = [], []
    for tf in events.RULES:
        df = events.load("ETHUSDT", tf)
        step = df.index.to_series().diff().median()
        missing = int((df.index[-1] - df.index[0]) / step) + 1 - len(df)
        got = events.find(df, tf)
        coverage.append({"timeframe": tf, "candles": len(df), "first": df.index[0], "last": df.index[-1],
                         "missing_candles": missing, "booms": len(got)})
        found += got
        print(f"{tf:4} candles={len(df):7} missing={missing} booms={len(got)} "
              f"(pump {sum(e['direction'] == 'PUMP' for e in got)}, dump {sum(e['direction'] == 'DUMP' for e in got)})")
    ctx = context.Context()
    master = events.cluster([e for e in found if e["timeframe"] in events.FAST])
    big = [e for e in found if e["timeframe"] not in events.FAST]
    master = [{**e, **ctx.describe(e)} for e in master]
    big = [{**e, **ctx.describe(e)} for e in big]
    pd.DataFrame(found).to_csv(OUT / "booms.csv", index=False)
    pd.DataFrame(master).to_csv(OUT / "events.csv", index=False)
    pd.DataFrame(big).to_csv(OUT / "big_moves.csv", index=False)
    pd.DataFrame(coverage).to_csv(OUT / "coverage.csv", index=False)
    print(f"\nfast events (1m-1h joined): {len(master)}   big moves (4h, 1d): {len(big)}")
    tags = pd.Series([t for e in master for t in e["cause_tags"].split(", ")]).value_counts()
    print(tags.to_string())


if __name__ == "__main__":
    main()
