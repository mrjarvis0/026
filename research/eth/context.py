"""What else was happening at each boom: BTC, open interest, funding, positioning, US data releases,
daily on-chain flows. Every column is an observation; the cause column built from them is a hypothesis
with its evidence written next to it.
"""
from __future__ import annotations

import io
import json
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

import events

RAW = events.RAW
ET = ZoneInfo("America/New_York")

# Official calendars (read 2026-12-01): federalreserve.gov/monetarypolicy/fomccalendars.htm,
# bls.gov/schedule/news_release/{cpi,empsit}.htm. BLS states 08:30 ET. The Fed page gives dates only;
# 14:00 ET is the usual statement time and is an assumption here.
FOMC = "2025-12-10 2026-01-28 2026-03-18 2026-04-29 2026-06-17 2026-07-29 2026-09-16 2026-10-28".split()
CPI = ("2025-12-18 2026-01-13 2026-02-13 2026-03-11 2026-04-10 2026-05-12 2026-06-10 2026-07-14 "
       "2026-08-12 2026-09-11 2026-10-14 2026-11-10").split()
JOBS = ("2025-12-16 2026-01-09 2026-02-11 2026-03-06 2026-04-03 2026-05-08 2026-06-05 2026-07-02 "
        "2026-08-07 2026-09-04 2026-10-02 2026-11-06").split()


def releases() -> list[tuple[pd.Timestamp, str]]:
    out = []
    for days, clock, label in ((FOMC, "14:00", "Fed rate decision (FOMC)"), (CPI, "08:30", "US CPI (mehangai)"),
                               (JOBS, "08:30", "US jobs report")):
        for day in days:
            local = datetime.fromisoformat(f"{day}T{clock}").replace(tzinfo=ET)
            out.append((pd.Timestamp(local).tz_convert("UTC"), label))
    return sorted(out)


def near_release(start: pd.Timestamp, end: pd.Timestamp, cal) -> tuple[str, float] | None:
    """A release from 30 min before the move starts until it ends; minutes from release to start."""
    for at, label in cal:
        if start - pd.Timedelta("30min") <= at <= end:
            return label, (start - at).total_seconds() / 60
    return None


def _zips(pattern: str, **kw) -> pd.DataFrame:
    frames = []
    for path in sorted(RAW.glob(pattern)):
        with zipfile.ZipFile(path) as z:
            frames.append(pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), **kw))
    return pd.concat(frames, ignore_index=True)


def metrics() -> pd.DataFrame:
    m = _zips("futures/um/daily/metrics/ETHUSDT/*.zip")
    m.index = pd.to_datetime(m.create_time, utc=True)
    m = m[~m.index.duplicated()].sort_index()
    return m.rename(columns={"sum_open_interest": "oi", "count_long_short_ratio": "long_short",
                             "sum_toptrader_long_short_ratio": "top_long_short",
                             "sum_taker_long_short_vol_ratio": "taker_ratio"})


def funding() -> pd.Series:
    f = _zips("futures/um/monthly/fundingRate/ETHUSDT/*.zip")
    s = pd.Series(f.last_funding_rate.to_numpy(float), index=pd.to_datetime(f.calc_time, unit="ms", utc=True))
    extra = RAW / "funding_2026-11.json"
    if extra.exists():
        rows = json.loads(extra.read_text(encoding="utf-8"))
        s = pd.concat([s, pd.Series([float(r["fundingRate"]) for r in rows],
                                    index=pd.to_datetime([r["fundingTime"] for r in rows], unit="ms", utc=True))])
    return s[~s.index.duplicated()].sort_index()


def onchain() -> pd.DataFrame:
    """Daily on-chain figures: CoinMetrics community API and DefiLlama stablecoin supply (public)."""
    cache = RAW / "onchain_daily.csv"
    if cache.exists():
        return pd.read_csv(cache, index_col=0, parse_dates=True)
    url = ("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=eth"
           "&metrics=FlowInExUSD,FlowOutExUSD,TxCnt,FeeTotNtv&start_time=2025-10-01&end_time=2026-11-30"
           "&frequency=1d&page_size=1000")
    rows = json.loads(urllib.request.urlopen(url, timeout=120).read())["data"]
    d = pd.DataFrame(rows)
    d.index = pd.to_datetime(d.time, utc=True)
    d = d[["FlowInExUSD", "FlowOutExUSD", "TxCnt", "FeeTotNtv"]].astype(float)
    d["exchange_netflow_usd"] = d.FlowInExUSD - d.FlowOutExUSD
    stable = json.loads(urllib.request.urlopen("https://stablecoins.llama.fi/stablecoincharts/all", timeout=120).read())
    s = pd.Series({pd.Timestamp(int(r["date"]), unit="s", tz="UTC"): r["totalCirculatingUSD"].get("peggedUSD", np.nan)
                   for r in stable})
    d["stablecoin_supply_usd"] = s.reindex(d.index)
    d.to_csv(cache)
    return d


def _before(series: pd.Series | pd.DataFrame, at: pd.Timestamp):
    """The last observation at or before `at`, or None."""
    i = series.index.searchsorted(at, side="right") - 1
    return None if i < 0 else series.iloc[i]


def _z(series: pd.Series, at: pd.Timestamp, look: int = 30) -> float | None:
    """How unusual the day's value is against the `look` days before it."""
    day = at.floor("D")
    past = series[(series.index < day) & (series.index >= day - pd.Timedelta(days=look))].dropna()
    now = series.get(day)
    if now is None or pd.isna(now) or len(past) < 20 or past.std() == 0:
        return None
    return round(float((now - past.mean()) / past.std()), 1)


class Context:
    def __init__(self):
        self.eth = events.load("ETHUSDT", "5m")
        self.btc = events.load("BTCUSDT", "5m")
        self.m, self.f, self.chain, self.cal = metrics(), funding(), onchain(), releases()

    def describe(self, e: dict) -> dict:
        start, end = e["start_utc"], e["end_utc"]
        minutes = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440}[e["timeframe"]]
        t0 = start + pd.Timedelta(minutes=minutes)          # the start candle's close
        t1 = end + pd.Timedelta(minutes=minutes)
        out: dict = {}
        sign = 1 if e["direction"] == "PUMP" else -1
        b0 = _before(self.btc.close, t0 - pd.Timedelta("5min"))
        part = self.btc[(self.btc.index >= t0 - pd.Timedelta("5min")) & (self.btc.index < t1)]
        if b0 is not None and len(part):
            far = part.high.max() if sign > 0 else part.low.min()
            out["btc_move_pct"] = round(float(far / b0 - 1) * 100, 2)
        m0, m1, day_ago = (_before(self.m, t) for t in (t0, t1, t0 - pd.Timedelta("24h")))
        if m0 is not None and m1 is not None and m0.oi:
            out["oi_change_pct"] = round(float(m1.oi / m0.oi - 1) * 100, 2)
            out["long_short_before"] = round(float(m0.long_short), 2)
            out["top_trader_ls_before"] = round(float(m0.top_long_short), 2)
        if m0 is not None and day_ago is not None and day_ago.oi:
            out["oi_24h_before_pct"] = round(float(m0.oi / day_ago.oi - 1) * 100, 2)
        rate = _before(self.f, t0)
        out["funding_before_pct"] = None if rate is None else round(float(rate) * 100, 4)
        prior = self.eth[(self.eth.index >= t0 - pd.Timedelta("24h")) & (self.eth.index < t0)]
        if len(prior) > 200:
            out["eth_24h_before_pct"] = round(float(prior.close.iloc[-1] / prior.close.iloc[0] - 1) * 100, 2)
            out["range_24h_before_pct"] = round(float(prior.high.max() / prior.low.min() - 1) * 100, 2)
            last_hour = prior.volume.iloc[-12:].mean()
            out["volume_last_hour_x"] = round(float(last_hour / prior.volume.mean()), 1)
        hit = near_release(t0, t1, self.cal)
        out["us_release"] = None if hit is None else hit[0]
        out["minutes_after_release"] = None if hit is None else int(hit[1])
        out["exchange_netflow_z"] = _z(self.chain.exchange_netflow_usd, t0)
        out["gas_fees_z"] = _z(self.chain.FeeTotNtv, t0)
        stable = self.chain.stablecoin_supply_usd.dropna()
        a, b = _before(stable, t0), _before(stable, t0 - pd.Timedelta("7D"))
        out["stablecoin_7d_pct"] = None if a is None or b is None else round(float(a / b - 1) * 100, 2)
        out.update(cause(e, out))
        return out


def cause(e: dict, c: dict) -> dict:
    """Mechanical reading of the observations. Several can hold; none is proof."""
    up = e["direction"] == "PUMP"
    tags, evidence = [], []
    if c.get("us_release") is not None and -5 <= c["minutes_after_release"] <= 60:
        tags.append("US data / Fed")
        evidence.append(f"{c['us_release']} ke {c['minutes_after_release']} min baad shuru")
    oi = c.get("oi_change_pct")
    if oi is not None and oi <= -3:
        tags.append("short squeeze" if up else "long liquidation / deleveraging")
        evidence.append(f"open interest {oi}% (positions band hui)")
    elif oi is not None and oi >= 3:
        tags.append("naya leverage aaya")
        evidence.append(f"open interest +{oi}% (nayi positions)")
    btc, eth = c.get("btc_move_pct"), e["move_pct"]
    if btc is not None and eth:
        share = btc / eth
        if share >= 0.55:
            tags.append("poora market (BTC bhi)")
            evidence.append(f"BTC {btc:+}% jab ETH {eth:+}%")
        elif share < 0.3:
            tags.append("sirf ETH")
            evidence.append(f"BTC sirf {btc:+}% jab ETH {eth:+}%")
    return {"cause_tags": ", ".join(tags) or "saaf wajah data me nahi", "evidence": "; ".join(evidence)}
