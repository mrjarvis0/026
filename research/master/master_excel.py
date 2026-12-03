"""MASTER_top5_research.xlsx (summary) and <COIN>_5yr_booms.xlsx (every boom of one coin).

    python master_excel.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "btc"), str(HERE.parent / "eth"), str(HERE)]
import build_excel as single  # noqa: E402  (booms_table from the BTC workbook)
import events  # noqa: E402
import xlsx  # noqa: E402

from fetch import COINS  # noqa: E402

OUT = HERE / "data" / "out"
BIG_ROWS = 150


def read(coin: str, kind: str) -> pd.DataFrame:
    return pd.read_csv(OUT / f"{coin}_{kind}.csv", parse_dates=["start_utc", "end_utc"])


def main() -> None:
    verify = {c: json.loads((OUT / f"{c}_verify.json").read_text()) for c in COINS if (OUT / f"{c}_verify.json").exists()}
    have = [c for c in COINS if c in verify]
    cover = pd.concat([pd.read_csv(OUT / f"{c}_coverage.csv") for c in have])

    summary = [["Coin", "Timeframe", "Booms", "Pump", "Dump", "Candles", "Gayab candles", "Pehli", "Aakhri"]]
    for r in cover.itertuples():
        summary.append([r.coin, r.timeframe, r.booms, r.pumps, r.booms - r.pumps, r.candles, r.missing_candles,
                        r.first, r.last])
    first = len(summary) + 1
    summary += [[None], ["Kul booms (sab coins)", None, xlsx.Formula(f"SUM(C2:C{first - 1})", int(cover.booms.sum()))],
                [None], ["Period 2021-12-01 se 2026-11-30 (UTC). Boom ki definition: research/eth/events.py (RULES)."],
                ["Booms ka samay/price/move har ek raw candles se milaya gaya: dekhein sheet 'Jaanch'."]]

    checks = [["Coin", "Booms", "Galat booms", "Jude events", "Galat events", "Chhoote (1d)", "Chhoote (4h)", "Chhoote (1h)",
               "Chhoote (15m)", "Coinbase se milaye", "Usi disha me", "Median fark %", "1 point se zyada fark", "Coinbase par nahi"]]
    for c in have:
        v, o = verify[c], verify[c]["other_exchange"]
        miss = {tf: v["completeness"][tf]["not_near_any_listed_boom"] for tf in v["completeness"]}
        checks.append([c, v["booms"], v["boom_mismatches"], v["events"], v["event_mismatches"], miss["1d"], miss["4h"],
                       miss["1h"], miss["15m"], o["checked"], o["same_direction"], o["median_abs_diff"], o["over_1_point"],
                       o["not_available"]])

    patterns = [["Coin", "Saal", "3%+ events", "Pump", "US samay (12-17 UTC) me shuru", "US samay ka hulchul me hissa",
                 "24h ke andar dobara", "Ittefaq me kitna hota"]]
    co = [["Coin", "3%+ events", "BTC bhi kam se kam aadha hila", "Dobara 24h me (kul)", "Ittefaq me (kul)"]]
    for c in have:
        p = verify[c]["patterns"]
        for y in p["by_year"]:
            patterns.append([c, y["year"], y["events_3pct"], y["pumps"], y["us_hours_share"], y["us_hours_range_share"],
                             y["again_within_24h"], y["by_chance"]])
        co.append([c, p["events_3pct"], p.get("btc_moved_half_as_much"), p["clustering"]["observed"], p["clustering"]["random_mean"]])

    sheets = {"Saar": summary, "Jaanch": checks, "Saal dar saal": patterns, "Coins saath": co}
    for c in have:
        ev = read(c, "events")
        big = ev.reindex(ev.move_pct.abs().sort_values(ascending=False).index).head(BIG_ROWS)
        sheets[f"{c} bade events"] = single.booms_table(big, with_id=True)
    test = OUT / "test.json"
    if test.exists():
        t = json.loads(test.read_text())
        rows = [["Kitna aage", "Model", "Coin", "Alerts", "Alert ke baad boom", "Aam taur par", "95% neeche", "Chetavni",
                 "Shaant ghanton me chetavni", "Seedha niyam (24h range)", "Direction sahi", "Direction"]]
        for h in ("4h", "24h"):
            for kind, coins in t[h].items():
                for coin, r in coins.items():
                    m = r["model"]
                    rows.append([h, kind, coin, m["alerts"], m["precision"], m["base"], m["ci"][0], r["verdict"]["warning"],
                                 r["verdict"]["calm"], r["simple_rule"]["precision"], r["direction"]["accuracy"],
                                 r["verdict"]["direction"]])
        sheets["Detector test"] = rows
    xlsx.write(HERE / "MASTER_top5_research.xlsx", sheets)
    for c in have:
        b = read(c, "booms")
        per = {f"{tf} booms": single.booms_table(b[b.timeframe == tf]) for tf in events.RULES}
        xlsx.write(HERE / f"{c}_5yr_booms.xlsx", {**per, "Events": single.booms_table(read(c, "events"), with_id=True)})
    print(f"MASTER_top5_research.xlsx: {len(sheets)} sheets; coin workbooks: {have}")


if __name__ == "__main__":
    main()
