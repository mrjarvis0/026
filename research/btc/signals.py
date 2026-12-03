"""Hourly table of what was knowable at the start of each hour, in three groups:

  market  price, volume, BTC futures funding / open interest
  smart   "smart money": average trade size, top-trader long/short, CFTC CME positioning (from its
          publication time), daily exchange flows (from the day after)
  whale   moves of the tracked large wallets (from one hour after the block)

Every value at hour t uses only data that existed at t (tested).
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RAW = HERE / "data" / "raw"
SMART = HERE / "data" / "smart"
CHAIN = HERE / "data" / "chain"
WHALE_MOVE_BTC = 500


def _read(pattern: str, root: Path | None = None, **kw) -> pd.DataFrame:
    frames = []
    for path in sorted((root or RAW).glob(pattern)):
        with zipfile.ZipFile(path) as z:
            frames.append(pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), **kw))
    return pd.concat(frames, ignore_index=True)


def hourly_candles(symbol: str = "BTCUSDT", root: Path | None = None) -> pd.DataFrame:
    """1 h candles with quote volume, trade count and taker-buy volume."""
    d = _read(f"spot/*/klines/{symbol}/1h/*.zip", root, header=None, usecols=[0, 2, 3, 4, 5, 7, 8, 9])
    d.columns = ["t", "high", "low", "close", "volume", "quote", "trades", "taker_buy"]
    d.index = pd.to_datetime(d.t.where(d.t < 10**14, d.t // 1000), unit="ms", utc=True)
    d = d.drop(columns="t")[~d.index.duplicated()].sort_index()
    d.index = d.index + pd.Timedelta("1h")  # a candle is known when it closes
    return d.asfreq("1h")


def metrics(symbol: str = "BTCUSDT", root: Path | None = None) -> pd.DataFrame:
    m = _read(f"futures/um/daily/metrics/{symbol}/*.zip", root)
    m.index = pd.to_datetime(m.create_time, utc=True)
    m = m[~m.index.duplicated()].sort_index()
    return m.rename(columns={"sum_open_interest": "oi", "sum_toptrader_long_short_ratio": "top_ls",
                             "count_long_short_ratio": "all_ls", "sum_taker_long_short_vol_ratio": "taker_ratio"})


def funding(symbol: str = "BTCUSDT", root: Path | None = None, extra_name: str = "funding_2026-11.json") -> pd.Series:
    f = _read(f"futures/um/monthly/fundingRate/{symbol}/*.zip", root)
    s = pd.Series(f.last_funding_rate.to_numpy(float), index=pd.to_datetime(f.calc_time, unit="ms", utc=True))
    extra = (root or RAW) / extra_name
    if extra.exists():
        rows = json.loads(extra.read_text(encoding="utf-8"))
        s = pd.concat([s, pd.Series([float(r["fundingRate"]) for r in rows],
                                    index=pd.to_datetime([r["fundingTime"] for r in rows], unit="ms", utc=True))])
    return s[~s.index.duplicated()].sort_index()


def whale_moves(min_btc: float = WHALE_MOVE_BTC) -> pd.DataFrame:
    """Large movements of tracked wallets: time, address, entity, net BTC, internal or not."""
    stats = {json.loads(l)["address"]: json.loads(l)["entity"] for l in (CHAIN / "stats.jsonl").read_text().splitlines()}
    rows = []
    for path in sorted((CHAIN / "tx").glob("*.json")):
        d = json.loads(path.read_text(encoding="utf-8"))
        entity = stats.get(d["address"], "?")
        for t in d["txs"]:
            if t["time"] and abs(t["net_btc"]) >= min_btc:
                other = stats.get(t["other"])
                same = other is not None and other.split(" ")[0] == entity.split(" ")[0]
                rows.append({"time": pd.Timestamp(t["time"], unit="s", tz="UTC"), "address": d["address"],
                             "entity": entity, "net_btc": t["net_btc"], "other": t["other"], "other_entity": other,
                             "internal": same, "txid": t["txid"]})
    return pd.DataFrame(rows, columns=["time", "address", "entity", "net_btc", "other", "other_entity",
                                       "internal", "txid"]).sort_values("time")


def build(candles: pd.DataFrame, m: pd.DataFrame, fund: pd.Series, cot: pd.DataFrame, chain: pd.DataFrame,
          moves: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, list[str]]]:
    c = candles
    idx = c.index
    f = pd.DataFrame(index=idx)
    groups: dict[str, list[str]] = {"market": [], "smart": [], "whale": []}

    def add(group, name, series):
        f[name] = series
        groups[group].append(name)

    r = np.log(c.close).diff()
    sig = r.rolling(480, min_periods=200).std()
    for n in (1, 4, 24, 168):
        add("market", f"ret_{n}h", np.log(c.close / c.close.shift(n)) / (sig * np.sqrt(n)))
    add("market", "vol_ratio", r.rolling(24).std() / sig)
    add("market", "vol_level", sig)
    rng = (c.high - c.low) / c.close
    add("market", "range_1h_x", rng / rng.rolling(168, min_periods=72).mean())
    add("market", "range_24h", c.high.rolling(24).max() / c.low.rolling(24).min() - 1)
    add("market", "volume_x", c.volume / c.volume.rolling(168, min_periods=72).mean())
    add("market", "taker_share_4h", c.taker_buy.rolling(4).sum() / c.volume.rolling(4).sum())
    add("market", "hour", pd.Series(idx.hour, index=idx))
    add("market", "weekend", pd.Series((idx.dayofweek >= 5).astype(int), index=idx))
    add("market", "funding", fund.reindex(idx, method="ffill"))
    at = m[["oi", "top_ls", "all_ls", "taker_ratio"]].reindex(idx, method="ffill", limit=12)
    add("market", "oi_24h", at.oi / at.oi.shift(24) - 1)
    add("market", "oi_7d", at.oi / at.oi.shift(168) - 1)

    size = c.quote / c.trades
    add("smart", "trade_size_x", size / size.rolling(168, min_periods=72).mean())
    add("smart", "trade_size_24h_x", size.rolling(24).mean() / size.rolling(720, min_periods=200).mean())
    add("smart", "top_trader_ls", at.top_ls)
    add("smart", "top_vs_all_ls", at.top_ls / at.all_ls)
    add("smart", "taker_ratio_fut", at.taker_ratio)
    public = cot.set_index("public_from")
    for who in ("asset_mgr", "lev_funds", "dealer"):
        net = (public[f"{who}_long"] - public[f"{who}_short"]) / public.open_interest
        add("smart", f"cot_{who}_net", net.reindex(idx, method="ffill"))
        add("smart", f"cot_{who}_4w_change", (net - net.shift(4)).reindex(idx, method="ffill"))
    day = chain.copy()
    day.index = day.index + pd.Timedelta("1D")  # a day's flows are known after it ends
    net = (day.FlowInExNtv - day.FlowOutExNtv)
    add("smart", "exch_netflow_z", ((net - net.rolling(30).mean()) / net.rolling(30).std()).reindex(idx, method="ffill"))
    add("smart", "exch_inflow_x", (day.FlowInExNtv / day.FlowInExNtv.rolling(30).mean()).reindex(idx, method="ffill"))
    add("smart", "exch_supply_7d", (day.SplyExNtv / day.SplyExNtv.shift(7) - 1).reindex(idx, method="ffill"))
    add("smart", "onchain_value_x",
        (day.onchain_value_btc / day.onchain_value_btc.rolling(30, min_periods=20).mean()).reindex(idx, method="ffill"))

    mv = moves[~moves.internal.astype(bool)] if len(moves) else moves
    seen = pd.Series(mv.time.dt.ceil("1h") + pd.Timedelta("1h")) if len(mv) else pd.Series(dtype="datetime64[ns, UTC]")

    def per_hour(values: np.ndarray) -> pd.Series:
        return pd.Series(values, index=seen).groupby(level=0).sum().reindex(idx, fill_value=0.0) if len(mv) else pd.Series(0.0, index=idx)

    count = per_hour(np.ones(len(mv)))
    out = per_hour(np.where(mv.net_btc < 0, -mv.net_btc, 0.0) if len(mv) else np.array([]))
    into = per_hour(np.where(mv.net_btc > 0, mv.net_btc, 0.0) if len(mv) else np.array([]))
    for hours in (6, 24):
        add("whale", f"whale_moves_{hours}h", count.rolling(hours, min_periods=1).sum())
        add("whale", f"whale_out_{hours}h", np.log1p(out.rolling(hours, min_periods=1).sum()))
        add("whale", f"whale_in_{hours}h", np.log1p(into.rolling(hours, min_periods=1).sum()))
    return f.replace([np.inf, -np.inf], np.nan), groups


def load_all() -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    cot = pd.read_csv(SMART / "cot_btc.csv", parse_dates=["report_date", "public_from"])
    chain = pd.read_csv(SMART / "chain_daily.csv", index_col=0, parse_dates=True)
    candles = hourly_candles()
    f, groups = build(candles, metrics(), funding(), cot, chain, whale_moves())
    return f, groups, candles
