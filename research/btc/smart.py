"""Other "smart money" views, all public: CME futures positioning (CFTC), exchange flows (CoinMetrics),
estimated on-chain value moved (blockchain.com).

    python smart.py   -> data/smart/cot_btc.csv, data/smart/chain_daily.csv
"""
from __future__ import annotations

import io
import json
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent / "data" / "smart"
YEARS = range(2020, 2027)
CODE = "133741"  # CFTC contract code: CME Bitcoin (5 BTC) futures
# Positions are as of Tuesday and published the following Friday 15:30 ET.
PUBLISH_LAG = pd.Timedelta(days=3, hours=21)


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "research-client"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def cot() -> pd.DataFrame:
    frames = []
    for year in YEARS:
        raw = _get(f"https://www.cftc.gov/files/dea/history/fut_fin_txt_{year}.zip")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            d = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), low_memory=False)
        frames.append(d[d.CFTC_Contract_Market_Code.astype(str).str.strip() == CODE])
    d = pd.concat(frames)
    date_col = next(c for c in d.columns if c.startswith("Report_Date_as_YYYY"))
    out = pd.DataFrame({
        "report_date": pd.to_datetime(d[date_col], utc=True),
        "open_interest": d.Open_Interest_All,
        "asset_mgr_long": d.Asset_Mgr_Positions_Long_All, "asset_mgr_short": d.Asset_Mgr_Positions_Short_All,
        "lev_funds_long": d.Lev_Money_Positions_Long_All, "lev_funds_short": d.Lev_Money_Positions_Short_All,
        "dealer_long": d.Dealer_Positions_Long_All, "dealer_short": d.Dealer_Positions_Short_All,
    }).sort_values("report_date").drop_duplicates("report_date")
    out["public_from"] = out.report_date + PUBLISH_LAG  # use only from here: no look-ahead
    return out


def chain_daily() -> pd.DataFrame:
    url = ("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc"
           "&metrics=FlowInExNtv,FlowOutExNtv,SplyExNtv,AdrBalCnt,TxTfrCnt&start_time=2019-10-01"
           "&end_time=2026-11-30&frequency=1d&page_size=10000")
    rows = json.loads(_get(url))["data"]
    d = pd.DataFrame(rows)
    d.index = pd.to_datetime(d.time, utc=True)
    d = d[["FlowInExNtv", "FlowOutExNtv", "SplyExNtv", "AdrBalCnt", "TxTfrCnt"]].astype(float)
    value = json.loads(_get("https://api.blockchain.info/charts/estimated-transaction-volume?timespan=all&format=json&sampled=false"))
    v = pd.Series({pd.Timestamp(p["x"], unit="s", tz="UTC").floor("D"): p["y"] for p in value["values"]})
    d["onchain_value_btc"] = v.reindex(d.index)
    return d


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    c = cot()
    c.to_csv(OUT / "cot_btc.csv", index=False)
    print(f"CFTC weeks: {len(c)}  {c.report_date.min():%Y-%m-%d} .. {c.report_date.max():%Y-%m-%d}")
    d = chain_daily()
    d.to_csv(OUT / "chain_daily.csv")
    print(f"daily on-chain rows: {len(d)}  {d.index.min():%Y-%m-%d} .. {d.index.max():%Y-%m-%d}")
    print(d.notna().sum().to_dict())
