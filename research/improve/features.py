"""Hourly features for the improvement experiments. Row t = what was known when the hour ending at t
closed (candles that opened before t). Groups are named so experiments can add or drop them.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

GROUPS = {
    "base": ["ret_1h", "ret_4h", "ret_24h", "ret_168h", "vol_ratio", "vol_level", "range_1h_x", "range_24h",
             "volume_x", "taker_share_4h", "hour", "weekend"],
    "har": ["rv_1h", "rv_4h_x", "rv_24h", "rv_7d", "rv_30d", "rv_ratio_1d_30d", "max5m_1h", "max5m_4h",
            "jump_share_24h", "up_down_rv_24h"],
    "flow": ["trades_x", "trade_size_x", "imbalance_1h", "imbalance_24h", "trades_24h_x"],
    "positioning": ["funding", "funding_7d", "oi_1h", "oi_24h", "oi_7d", "top_ls", "all_ls", "taker_ratio", "top_vs_all"],
    "cross": ["others_rv_4h_x", "others_spiking", "btc_ret_1h", "btc_rv_4h_x"],
    "dvol": ["dvol", "dvol_24h_change", "dvol_vs_rv", "dvol_7d_z"],
}


def _x(s: pd.Series, window: int = 168) -> pd.Series:
    return s / s.rolling(window, min_periods=window // 2).mean()


def coin_features(five: pd.DataFrame, m: pd.DataFrame, funding: pd.Series, dvol: pd.Series) -> pd.DataFrame:
    """`five`: 5 m candles indexed by OPEN time. `dvol`: hourly implied volatility indexed by open time."""
    r = np.log(five.close).diff()
    hourly = {"label": "right", "closed": "left"}  # the hour labelled t holds candles opening in [t-1h, t)
    h = five.resample("1h", **hourly).agg({"high": "max", "low": "min", "close": "last", "volume": "sum",
                                           "quote": "sum", "trades": "sum", "taker_buy": "sum"})
    sq = (r**2).resample("1h", **hourly).sum(min_count=1)
    bi = (r.abs() * r.abs().shift(1) * np.pi / 2).resample("1h", **hourly).sum(min_count=1)
    up = (r.clip(lower=0) ** 2).resample("1h", **hourly).sum(min_count=1)
    down = (r.clip(upper=0) ** 2).resample("1h", **hourly).sum(min_count=1)
    big = r.abs().resample("1h", **hourly).max()

    f = pd.DataFrame(index=h.index)
    lr = np.log(h.close).diff()
    sig = lr.rolling(480, min_periods=200).std()
    for n in (1, 4, 24, 168):
        f[f"ret_{n}h"] = np.log(h.close / h.close.shift(n)) / (sig * np.sqrt(n))
    f["vol_ratio"] = lr.rolling(24).std() / sig
    f["vol_level"] = sig
    rng = (h.high - h.low) / h.close
    f["range_1h_x"] = _x(rng)
    f["range_24h"] = h.high.rolling(24).max() / h.low.rolling(24).min() - 1
    f["volume_x"] = _x(h.volume)
    f["taker_share_4h"] = h.taker_buy.rolling(4).sum() / h.volume.rolling(4).sum()
    f["hour"] = f.index.hour
    f["weekend"] = (f.index.dayofweek >= 5).astype(int)

    rv = lambda n: np.sqrt(sq.rolling(n, min_periods=max(1, n // 2)).mean())
    long = rv(720)
    f["rv_1h"] = rv(1)
    f["rv_4h_x"] = rv(4) / long
    f["rv_24h"], f["rv_7d"], f["rv_30d"] = rv(24), rv(168), long
    f["rv_ratio_1d_30d"] = rv(24) / long
    f["max5m_1h"] = big / long * np.sqrt(12)
    f["max5m_4h"] = big.rolling(4).max() / long * np.sqrt(12)
    total = sq.rolling(24).sum()
    f["jump_share_24h"] = ((total - bi.rolling(24).sum()) / total).clip(lower=0)
    f["up_down_rv_24h"] = (up.rolling(24).sum() - down.rolling(24).sum()) / total

    size = h.quote / h.trades
    f["trades_x"], f["trade_size_x"] = _x(h.trades), _x(size)
    signed = 2 * h.taker_buy - h.volume
    f["imbalance_1h"] = signed / h.volume
    f["imbalance_24h"] = signed.rolling(24).sum() / h.volume.rolling(24).sum()
    f["trades_24h_x"] = h.trades.rolling(24).sum() / h.trades.rolling(720, min_periods=200).mean() / 24

    f["funding"] = funding.reindex(f.index, method="ffill")
    f["funding_7d"] = f.funding.rolling(168, min_periods=24).mean()
    at = m[["oi", "top_ls", "all_ls", "taker_ratio"]].reindex(f.index, method="ffill", limit=12)
    for n, name in ((1, "oi_1h"), (24, "oi_24h"), (168, "oi_7d")):
        f[name] = at.oi / at.oi.shift(n) - 1
    f["top_ls"], f["all_ls"], f["taker_ratio"] = at.top_ls, at.all_ls, at.taker_ratio
    f["top_vs_all"] = at.top_ls / at.all_ls

    # implied volatility: the candle that opened at t-1h has closed by t
    v = dvol.copy()
    v.index = v.index + pd.Timedelta("1h")
    v = v.reindex(f.index, method="ffill", limit=6)
    f["dvol"] = v
    f["dvol_24h_change"] = v / v.shift(24) - 1
    # annualised implied (%) against the last day's realised, both as annual %
    f["dvol_vs_rv"] = v / (f.rv_24h * np.sqrt(12 * 24 * 365) * 100)
    f["dvol_7d_z"] = (v - v.rolling(168, min_periods=48).mean()) / v.rolling(168, min_periods=48).std()
    return f.replace([np.inf, -np.inf], np.nan)


def add_cross(frames: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """What the OTHER coins are doing at the same hour."""
    table = pd.DataFrame({c: f["rv_4h_x"] for c, f in frames.items()})
    out = {}
    for coin, f in frames.items():
        others = table.drop(columns=coin).reindex(f.index)
        f = f.copy()
        f["others_rv_4h_x"] = others.mean(axis=1)
        f["others_spiking"] = (others > 1.5).sum(axis=1).astype(float)
        if "BTC" in frames:
            f["btc_ret_1h"] = frames["BTC"].ret_1h.reindex(f.index)
            f["btc_rv_4h_x"] = frames["BTC"].rv_4h_x.reindex(f.index)
        out[coin] = f
    return out


def surprise_labels(h: pd.DataFrame, horizon: int, k: float = 3.0) -> tuple[pd.Series, pd.Series]:
    """Volatility-adjusted boom: within the next `horizon` hours price travels k x (30-day hourly
    volatility) x sqrt(horizon). Returns (1/0/NaN, +1/-1/0): which barrier came first."""
    sig = np.log(h.close).diff().rolling(720, min_periods=240).std().to_numpy()
    close, high, low = h.close.to_numpy(float), h.high.to_numpy(float), h.low.to_numpy(float)
    barrier = k * sig * np.sqrt(horizon)
    n = len(h)
    first_up, first_down = np.full(n, horizon + 1), np.full(n, horizon + 1)
    seen = np.arange(n) + horizon < n
    for step in range(1, horizon + 1):
        hi = np.r_[high[step:], np.full(step, np.nan)]
        lo = np.r_[low[step:], np.full(step, np.nan)]
        seen &= ~np.isnan(hi)
        first_up[(hi >= close * (1 + barrier)) & (first_up > horizon)] = step
        first_down[(lo <= close * (1 - barrier)) & (first_down > horizon)] = step
    y = ((first_up <= horizon) | (first_down <= horizon)).astype(float)
    way = np.where(first_up < first_down, 1.0, np.where(first_down < first_up, -1.0, 0.0))
    unknown = ~seen | np.isnan(barrier)
    y[unknown], way[unknown] = np.nan, 0.0
    return pd.Series(y, index=h.index), pd.Series(way, index=h.index)
