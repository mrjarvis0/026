"""BTC_boom_research.xlsx from data/out.    python build_excel.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eth"))
import events  # noqa: E402
import xlsx  # noqa: E402

import signals  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "out"
IST = pd.Timedelta("5h30min")
MINUTES = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440}


def booms_table(d: pd.DataFrame, with_id: bool = False) -> list[list]:
    head = (["ID"] if with_id else []) + [
        "Timeframe", "Pump / Dump", "Date (UTC)", "Time UTC", "Time IST", "Move %", "Kitne minute", "Shuru ka price",
        "Aakhri price", "Achanak?", "Aam se kitna guna", "Volume guna", "Zordaar kharid %", "Data gap?"]
    rows = [head]
    for r in d.sort_values("start_utc").itertuples():
        gap = (r.end_utc - r.start_utc).total_seconds() / 60 > r.duration_min + 0.5
        rows.append(([r.id] if with_id else []) + [
            r.timeframe, r.direction, r.start_utc.strftime("%Y-%m-%d"), r.start_utc.strftime("%H:%M"),
            (r.start_utc + IST).strftime("%Y-%m-%d %H:%M"), r.move_pct, r.duration_min, r.price_start, r.price_extreme,
            r.sudden, r.times_usual, r.volume_x, r.taker_buy_pct, "HAAN" if gap else ""])
    return rows


def context_columns(big: pd.DataFrame) -> list[list]:
    """For the largest events: smart money and whale readings in the hour before they started."""
    f, _, _ = signals.load_all()
    moves = signals.whale_moves(500)
    head = ["ID", "Date (UTC)", "Pump / Dump", "Move %", "Avg trade size (aam se guna)", "Top traders long/short",
            "CME asset managers net", "CME leveraged funds net", "Exchange netflow z (pichhla din)",
            "Open interest 24h %", "Funding %", "24h pehle whale transfers (500+ BTC)", "Unme bahar gaya BTC",
            "Unme andar aaya BTC", "Kin ke wallets"]
    rows = [head]
    for r in big.sort_values("start_utc").itertuples():
        at = r.start_utc.floor("1h")
        v = f.loc[at] if at in f.index else None
        w = moves[(moves.time >= at - pd.Timedelta("24h")) & (moves.time < at) & ~moves.internal.astype(bool)]

        def g(col, scale=1.0):
            return None if v is None or pd.isna(v[col]) else round(float(v[col]) * scale, 3)

        rows.append([r.id, r.start_utc.strftime("%Y-%m-%d %H:%M"), r.direction, r.move_pct, g("trade_size_x"),
                     g("top_trader_ls"), g("cot_asset_mgr_net"), g("cot_lev_funds_net"), g("exch_netflow_z"),
                     g("oi_24h", 100), g("funding", 100), int(len(w)),
                     round(float(-w[w.net_btc < 0].net_btc.sum()), 1), round(float(w[w.net_btc > 0].net_btc.sum()), 1),
                     ", ".join(sorted(set(w.entity))[:8])])
    return rows


def main() -> None:
    read = lambda n: pd.read_csv(OUT / n, parse_dates=["start_utc", "end_utc"])
    booms, master = read("booms.csv"), read("events.csv")
    coverage = pd.read_csv(OUT / "coverage.csv")
    verify = json.loads((OUT / "verify.json").read_text())
    big = master[master.move_pct.abs() >= 5]

    summary = [["Cheez", "Pump", "Dump", "Kul"]]
    for i, tf in enumerate(events.RULES):
        part = booms[booms.timeframe == tf]
        up, down = int((part.direction == "PUMP").sum()), int((part.direction == "DUMP").sum())
        sheet = f"'{tf} booms'"
        summary.append([f"{tf} booms", xlsx.Formula(f'COUNTIF({sheet}!B:B,"PUMP")', up),
                        xlsx.Formula(f'COUNTIF({sheet}!B:B,"DUMP")', down), xlsx.Formula(f"B{i + 2}+C{i + 2}", up + down)])
    summary += [[None], ["Period: 2020-01-01 se 2026-11-30 (UTC). Definition ETH study wali hi (research/eth/events.py)."],
                ["Events = 1m-1h ke jude hue booms. Bade = 5%+."],
                ["Whale/smart money labels sources ke dawe hain; dekhein BTC_whales.xlsx."]]

    years = [["Saal", "3%+ events", "Pumps", "US samay (12-17 UTC) me shuru", "US samay ka hulchul me hissa",
              "24h ke andar dobara", "Ittefaq me kitna hota"]]
    years += [[r["year"], r["events_3pct"], r["pumps"], r["us_hours_share"], r["us_hours_range_share"],
               r["cluster_observed"], r["cluster_random_mean"]] for r in verify["replication"]["by_year"]]

    checks = [["Jaanch", "Nateeja"],
              ["Har boom raw candles se mila", f"{verify['raw_check']['booms']} me {verify['raw_check']['mismatches']} mismatch"]]
    checks += [["Har jude hue event ka samay, price, move raw se", f"{verify['event_check']['events']} me {verify['event_check']['mismatches']} mismatch"]]
    checks += [[f"Chhoote hue boom ki talash ({tf})", f"{v['not_near_any_listed_boom']} candle chhooti, {v['candles_in_a_qualifying_move']} me se"]
               for tf, v in verify["completeness"].items()]
    checks += [["Sabse badi hourly candles list me", f"{verify['biggest_hourly_candles']['inside_a_listed_boom']} / {verify['biggest_hourly_candles']['count']}"],
               ["Coinbase par wahi disha", f"{verify['coinbase']['same_direction']} / {verify['coinbase']['checked']} (median fark {verify['coinbase']['median_abs_diff']} point)"]]
    checks += [[None], ["Date", "Binance %", "Coinbase %"]]
    checks += [[r.get("date"), r.get("binance_pct"), r.get("coinbase_pct", r.get("error"))] for r in verify["coinbase"]["rows"]]

    sheets = {"Saar": summary, "Saal dar saal": years,
              "Bade events 5pct": booms_table(big, with_id=True),
              "Bade events smart money": context_columns(big),
              "Sab events": booms_table(master, with_id=True)}
    for tf in events.RULES:
        sheets[f"{tf} booms"] = booms_table(booms[booms.timeframe == tf])
    studies_path, test_path = OUT / "studies.json", OUT / "detector_test.json"
    if studies_path.exists():
        s = json.loads(studies_path.read_text())
        rows = [["Halaat", "Kitne din", "Agle 24h me boom", "Aam taur par", "95% range neeche", "95% range upar",
                 "Fark saabit?", "Booms me upar ka hissa", "Aam taur par upar"]]
        for k, v in s.items():
            if isinstance(v, dict):
                ci = v.get("ci", [None, None])
                rows.append([k, v.get("days"), v.get("boom_in_24h"), v.get("base"), ci[0], ci[1],
                             "haan" if v.get("differs") else "nahi", v.get("up_share_of_booms"), v.get("up_share_base")])
        sheets["Whale smart studies"] = rows
    if test_path.exists():
        t = json.loads(test_path.read_text())
        rows = [["Kitna aage", "Features", "Alerts", "Alert ke baad boom", "Aam taur par", "95% neeche", "95% upar",
                 "Direction sahi", "Boom pakde"]]
        for h in ("4h", "24h"):
            for name, v in t[h]["sets"].items():
                rows.append([h, name, v["alerts"], v["precision"], v["base_rate"], v["precision_ci"][0],
                             v["precision_ci"][1], v["direction_accuracy"], v["recall"]])
        rows += [[None], ["Kitna aage", "Sawal", "Nateeja"]]
        rows += [[h, q, res] for h in ("4h", "24h") for q, res in t[h]["verdict"].items()]
        sheets["Detector test"] = rows
    sheets["Jaanch"] = checks
    sheets["Data"] = [["Timeframe", "Candles", "Pehli", "Aakhri", "Gayab candles", "Booms"]] + \
        coverage[["timeframe", "candles", "first", "last", "missing_candles", "booms"]].values.tolist()
    xlsx.write(HERE / "BTC_boom_research.xlsx", sheets)
    print(f"BTC_boom_research.xlsx: {len(sheets)} sheets, big events {len(big)}")


if __name__ == "__main__":
    main()
