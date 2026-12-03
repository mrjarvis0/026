"""Build the workbook the operator asked for from data/out/*.

    python build_excel.py   -> ETH_boom_research.xlsx
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

import events
import xlsx

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "out"
BOOK = HERE / "ETH_boom_research.xlsx"
IST = pd.Timedelta("5h30min")

BASE = [("id", "ID"), ("timeframe", "Timeframe"), ("direction", "Pump / Dump"), ("date_utc", "Date (UTC)"),
        ("time_utc", "Time UTC"), ("time_ist", "Time IST (India)"), ("move_pct", "Move %"),
        ("duration_min", "Kitne minute"), ("price_start", "Shuru ka price"), ("price_extreme", "Aakhri price"),
        ("sudden", "Achanak? (1 candle me aadha+)"), ("times_usual", "Aam utaar-chadhav se kitna guna"),
        ("volume_x", "Volume aam se kitna guna"), ("taker_buy_pct", "Zordaar kharid %")]
MORE = [("btc_move_pct", "BTC move %"), ("oi_change_pct", "Open interest badlav %"),
        ("oi_24h_before_pct", "OI 24h pehle %"), ("funding_before_pct", "Funding % (pehle)"),
        ("long_short_before", "Long/Short accounts"), ("eth_24h_before_pct", "ETH 24h pehle %"),
        ("range_24h_before_pct", "24h range pehle %"), ("volume_last_hour_x", "Pichhle ghante volume x"),
        ("us_release", "US data / Fed (paas)"), ("minutes_after_release", "Release ke kitne min baad"),
        ("exchange_netflow_z", "Exchange netflow z (din)"), ("gas_fees_z", "Gas fees z (din)"),
        ("stablecoin_7d_pct", "Stablecoin supply 7d %"), ("cause_tags", "Data se sambhavit wajah"),
        ("evidence", "Saboot")]


def researched(row, known: pd.DataFrame):
    hit = known[(known.direction == row.direction) & (known.from_utc <= row.start_utc) & (row.start_utc <= known.to_utc)]
    return hit.iloc[0] if len(hit) else None


def table(df: pd.DataFrame, columns: list, extra: dict | None = None) -> list[list]:
    df = df.copy()
    df["date_utc"] = df.start_utc.dt.strftime("%Y-%m-%d")
    df["time_utc"] = df.start_utc.dt.strftime("%H:%M")
    df["time_ist"] = (df.start_utc + IST).dt.strftime("%Y-%m-%d %H:%M")
    have = [(k, label) for k, label in columns if k in df.columns]
    rows = [[label for _, label in have] + list(extra or {})]
    for i, rec in enumerate(df.to_dict("records")):
        row = [None if isinstance(rec[k], float) and pd.isna(rec[k]) else rec[k] for k, _ in have]
        rows.append(row + [values[i] for values in (extra or {}).values()])
    return rows


def main() -> None:
    read = lambda name: pd.read_csv(OUT / name, parse_dates=["start_utc", "end_utc"])
    booms, master = read("booms.csv"), read("events.csv")
    coverage = pd.read_csv(OUT / "coverage.csv")
    patterns = json.loads((OUT / "patterns.json").read_text(encoding="utf-8"))
    known = pd.read_csv(HERE / "causes_researched.csv", parse_dates=["from_utc", "to_utc"])
    for c in ("from_utc", "to_utc"):
        known[c] = known[c].dt.tz_localize("UTC")
    big = master[master.move_pct.abs() >= 5].sort_values("start_utc").reset_index(drop=True)

    hits = [researched(r, known) for r in big.itertuples()]
    headlines = []
    for r in big.itertuples():
        path = HERE / "data" / "news" / f"{r.id}.json"
        found = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        headlines.append(None if found is None else " | ".join(a["title"] for a in found[:3]))
    extra = {
        "Khabar ke mutabik wajah (web research)": [None if h is None else h.reported_cause for h in hits],
        "Is wajah par bharosa": ["koi khabar nahi mili/dhoondhi" if h is None else h.confidence for h in hits],
        "Data se mel / savdhani": [None if h is None else h.data_check for h in hits],
        "Source": [None if h is None else h.source for h in hits],
        "GDELT headlines (sirf jahan mili)": headlines,
    }
    big_rows = table(big, [*BASE, ("timeframes", "Kin timeframes par dikha"), *MORE], extra)

    summary = [["Cheez", "Pump", "Dump", "Kul"]]
    for i, tf in enumerate(events.RULES):
        sheet = f"'{tf} booms'"
        part = booms[booms.timeframe == tf]
        col = xlsx.column([k for k, _ in BASE if k != "id"].index("direction"))
        up, down = int((part.direction == "PUMP").sum()), int((part.direction == "DUMP").sum())
        r = i + 2
        summary.append([f"{tf} booms", xlsx.Formula(f'COUNTIF({sheet}!{col}:{col},"PUMP")', up),
                        xlsx.Formula(f'COUNTIF({sheet}!{col}:{col},"DUMP")', down),
                        xlsx.Formula(f"B{r}+C{r}", up + down)])
    window, floor, k, _ = zip(*events.RULES.values())
    summary += [[None], ["Boom ki definition (nateeje dekhne se pehle tay)"]]
    for tf, (w, fl, mult, _) in events.RULES.items():
        summary.append([f"{tf}: {w} candle ke andar kam se kam {fl:.1%} aur aam utaar-chadhav ka {mult} guna"])
    summary += [[None], ["Saal ke shuru ke kuch din sirf utaar-chadhav naapne me gaye (1m-15m: lagbhag 1 din, 1h: 4 din, 4h: 17 din, 1d: 20 din): unme boom nahi dhoonde"],
                ["Shuruaat = wo candle jiske baad move ka 90% abhi baaki tha"],
                ["Events = 1m se 1h tak ke ek hi taraf, ek ghante ke andar wale booms jode gaye"],
                ["'Wajah' saboot ke saath anumaan hai, saabit karan nahi"],
                ["Data: Binance public (spot candles, futures metrics, funding), CoinMetrics community, DefiLlama"],
                ["Period: 2025-12-01 se 2026-11-30 (UTC)"]]

    before = [["Cheez (boom shuru hone wale ghante se pehle)", "Aam ghanton ka median", "Boom se pehle median",
               "Booms jo top 10% me the", "Booms jo bottom 10% me the"]]
    for name, v in patterns["before_vs_all_hours"].items():
        before.append([name, v["median_all"], v["median_before_boom"], v["booms_in_top_10pct"], v["booms_in_bottom_10pct"]])
    before += [[None], ["3%+ events", patterns["big_events"]],
               ["12:00-17:00 UTC me shuru (din ka 21%)", patterns["share_started_12_to_17_utc"]],
               ["US data / Fed ke paas", patterns["share_near_us_release"]],
               ["wahi naap random samay ke liye", patterns["same_share_for_random_times"]],
               ["Pichhle event ke 24h ke andar", patterns["share_within_24h_of_previous"]],
               ["BTC bhi kam se kam aadha hila", patterns["share_btc_moved_over_half_as_much"]],
               ["Move ke dauran OI 3%+ gira", patterns["share_oi_fell_3pct_or_more"]]]

    warning = [["Tareeka", "Alerts (test)", "Alert ke baad 4h me boom", "Aam taur par", "Kitna guna", "Guna (95% ki nichli had)", "Kitne boom pakde"]]
    for name, v in patterns["early_warning"].items():
        if isinstance(v, dict):
            warning.append([name, v["alerts"], v["precision"], v["base_rate"], v["lift"], v["lift_low"], v["recall"]])
    warning += [[None], ["Sikhaya: 2025-12 se 2026-07. Parkha: 2026-08 se 11. Sirf ETH, isliye alerts bahut kam: nateeja kamzor saboot hai."]]

    data = [["Timeframe", "Candles", "Pehli", "Aakhri", "Gayab candles", "Booms mile"]]
    data += coverage[["timeframe", "candles", "first", "last", "missing_candles", "booms"]].values.tolist()

    sheets = {"Saar": summary, "Bade booms 5pct": big_rows,
              "Sab events": table(master, [*BASE, ("timeframes", "Kin timeframes par dikha"), *MORE])}
    for tf in events.RULES:
        sheets[f"{tf} booms"] = table(booms[booms.timeframe == tf].sort_values("start_utc"),
                                      [c for c in BASE if c[0] != "id"])
    sheets.update({"Patterns": before, "Early warning": warning, "Data": data})
    xlsx.write(BOOK, sheets)
    print(f"{BOOK.name}: {len(sheets)} sheets, big events {len(big)}, with researched cause {sum(h is not None for h in hits)}, "
          f"headlines for {sum(h is not None for h in headlines)}")


if __name__ == "__main__":
    main()
