"""Can a large crypto price move be seen before it happens, and its direction?

A "boom" (fixed here, before any result was looked at): within the next `horizon` bars the price
first travels k * (recent per-bar volatility) * sqrt(horizon) from the current close, never less than
`floor`. Up if the upper barrier is hit first, down if the lower one is.

Rules that keep the answer honest:
- features use only bars up to and including t (tested);
- time split train 60 % / validation 20 % / holdout 20 %, with a gap of one horizon between them;
- everything is tried and tuned on train + validation; the holdout is opened once per question and
  every opening is written to holdout_log.jsonl.
Offline research: nothing here alerts, trades or touches the live agent.
"""
from __future__ import annotations

import gzip
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
# downloaded earlier by T03's idea lab (public Binance klines), 2024-11 to 2026-11
KLINES = HERE.parents[2] / "a005-market-feed/agents/T03_Strategy_Intelligence_Hub/data/research/klines"
# gold (XAUT) and tokenised stocks (SNDKB, SPCXB, SOXLB, NVDAB) are not crypto markets
SYMBOLS = ("BTC", "ETH", "BNB", "SOL", "XRP", "DOGE", "TRX", "SUI", "UNI", "NEAR", "ENA", "ONE", "PEPE", "ZEC", "HYPE")
SHORT, LONG = 24, 480  # feature windows, in bars


def load(symbol: str, tf: str, root: Path = KLINES) -> pd.DataFrame | None:
    path = root / f"{symbol}-USDT_{tf}.csv.gz"
    if not path.exists():
        return None
    with gzip.open(path, "rt") as fh:
        df = pd.read_csv(fh)
    df.index = pd.to_datetime(df.pop("ts"), utc=True)
    step = {"1m": "1min", "15m": "15min", "1h": "1h"}[tf]
    return df[~df.index.duplicated()].asfreq(step)  # a missing bar stays missing


def features(df: pd.DataFrame, btc: pd.DataFrame) -> pd.DataFrame:
    """Backward-looking only. Price quantities are in units of the coin's own recent volatility."""
    close, high, low, volume = df.Close, df.High, df.Low, df.Volume
    r = np.log(close).diff()
    sig_s = r.rolling(SHORT).std()
    sig_l = r.rolling(LONG).std()
    f = pd.DataFrame(index=df.index)
    for n in (1, 4, SHORT):
        f[f"ret_{n}"] = np.log(close / close.shift(n)) / (sig_l * np.sqrt(n))
    f["vol_ratio"] = sig_s / sig_l                       # < 1 compressed, > 1 already moving
    f["vol_level"] = sig_l
    f["range_ratio"] = ((high - low) / close).rolling(4).mean() / ((high - low) / close).rolling(LONG).mean()
    f["biggest_recent"] = r.abs().rolling(SHORT).max() / sig_l
    top, bottom = high.rolling(SHORT * 4).max(), low.rolling(SHORT * 4).min()
    f["range_pos"] = (close - bottom) / (top - bottom)
    f["below_high"] = np.log(top / close) / sig_l
    f["above_low"] = np.log(close / bottom) / sig_l
    f["squeeze"] = (high.rolling(SHORT).max() - low.rolling(SHORT).min()) / (top - bottom)
    logv = np.log1p(volume)
    f["volume_z"] = (logv - logv.rolling(LONG).mean()) / logv.rolling(LONG).std()
    f["volume_trend"] = volume.rolling(4).mean() / volume.rolling(LONG).mean()
    signed = np.sign(r) * volume                          # stand-in for buy/sell pressure
    f["pressure_4"] = signed.rolling(4).sum() / volume.rolling(4).sum()
    f["pressure_24"] = signed.rolling(SHORT).sum() / volume.rolling(SHORT).sum()
    spread = (high - low).replace(0, np.nan)
    f["close_in_bar"] = (close - low) / spread
    f["trend_long"] = np.log(close / close.rolling(LONG).mean()) / (sig_l * np.sqrt(LONG))
    b = np.log(btc.Close.reindex(df.index))
    b_sig = b.diff().rolling(LONG).std()
    f["btc_ret_1"] = b.diff() / b_sig
    f["btc_ret_4"] = b.diff(4) / (b_sig * 2)
    f["btc_vol_ratio"] = b.diff().rolling(SHORT).std() / b_sig
    f["lag_to_btc"] = f["btc_ret_4"] - f["ret_4"]
    hour = df.index.hour + df.index.minute / 60
    f["hour_sin"], f["hour_cos"] = np.sin(2 * np.pi * hour / 24), np.cos(2 * np.pi * hour / 24)
    f["weekend"] = (df.index.dayofweek >= 5).astype(float)
    return f.replace([np.inf, -np.inf], np.nan)


def labels(df: pd.DataFrame, horizon: int, k: float, floor: float) -> pd.Series:
    """+1 up boom, -1 down boom, 0 neither; NaN when the future (or today's volatility) is unknown
    or both barriers fall inside one bar."""
    close, high, low = (df[c].to_numpy(float) for c in ("Close", "High", "Low"))
    sigma = np.log(df.Close).diff().rolling(LONG).std().to_numpy()
    barrier = np.maximum(k * sigma * np.sqrt(horizon), floor)
    n = len(df)
    first_up = np.full(n, horizon + 1)
    first_down = np.full(n, horizon + 1)
    seen_all = np.arange(n) + horizon < n
    for step in range(1, horizon + 1):
        h = np.r_[high[step:], np.full(step, np.nan)]
        lo = np.r_[low[step:], np.full(step, np.nan)]
        seen_all &= ~np.isnan(h)
        up = (h >= close * (1 + barrier)) & (first_up > horizon)
        down = (lo <= close * (1 - barrier)) & (first_down > horizon)
        first_up[up], first_down[down] = step, step
    y = np.where(first_up < first_down, 1.0, np.where(first_down < first_up, -1.0, 0.0))
    y[(first_up == first_down) & (first_up <= horizon)] = np.nan
    y[~seen_all | np.isnan(barrier) | np.isnan(close)] = np.nan
    return pd.Series(y, index=df.index)


def split(times: pd.Series, horizon: pd.Timedelta) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    lo, hi = times.min(), times.max()
    a, b = lo + (hi - lo) * 0.6, lo + (hi - lo) * 0.8
    train = (times < a - horizon).to_numpy()
    valid = ((times >= a) & (times < b - horizon)).to_numpy()
    return train, valid, (times >= b).to_numpy()


def decluster(fire: np.ndarray, symbols: np.ndarray, horizon: int) -> np.ndarray:
    """One alert per episode: after an alert a symbol is quiet for `horizon` bars. Rows are in time
    order within each symbol."""
    out = np.zeros(len(fire), dtype=bool)
    until: dict = {}
    seen: dict = {}
    for i in np.arange(len(fire)):
        s = symbols[i]
        seen[s] = seen.get(s, -1) + 1
        if fire[i] and seen[s] >= until.get(s, 0):
            out[i] = True
            until[s] = seen[s] + horizon
    return out


def _model(name: str):
    if name == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=500))
    return HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, min_samples_leaf=500,
                                          l2_regularization=1.0, random_state=0)


def _interval(hit: np.ndarray, days: np.ndarray, seed: int = 0) -> tuple[float, float]:
    """95 % interval of a rate by resampling whole days: alerts on one day are not independent."""
    if len(hit) == 0:
        return float("nan"), float("nan")
    by = pd.DataFrame({"h": hit, "d": days}).groupby("d").h.agg(["sum", "count"]).to_numpy()
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(by), (2000, len(by)))
    rates = by[picks, 0].sum(1) / by[picks, 1].sum(1)
    return float(np.quantile(rates, 0.025)), float(np.quantile(rates, 0.975))


def score_alerts(fire, y, times: pd.Series, symbols, horizon: int, bar: pd.Timedelta) -> dict:
    """`y`: 1 = a boom follows. How often an alert is right, against how often any bar is."""
    alert = decluster(fire, symbols, horizon)
    base = float(y.mean())
    n = int(alert.sum())
    hits = y[alert]
    low, high = _interval(hits, times[alert].dt.floor("D").to_numpy())
    # recall: share of boom bars that had an alert in the horizon before them
    covered = pd.Series(alert.astype(float)).groupby(symbols).transform(
        lambda s: s.rolling(horizon, min_periods=1).max()).to_numpy().astype(bool)
    span_days = max((times.max() - times.min()) / pd.Timedelta("1D"), 1e-9)
    precision = float(hits.mean()) if n else float("nan")
    return {"alerts": n, "alerts_per_day": round(n / span_days, 2), "precision": precision, "base_rate": base,
            "lift": precision / base if n and base else float("nan"),
            "lift_low": low / base if n and base else float("nan"), "precision_ci": [low, high],
            "recall": float(covered[y == 1].mean()) if (y == 1).any() else float("nan")}


def study(x: pd.DataFrame, y: np.ndarray, times: pd.Series, symbols: np.ndarray, *, horizon: int,
          bar: pd.Timedelta, model: str, alert_share: float = 0.02, open_holdout: bool = False) -> dict:
    """Fit on train; the alert threshold is the score exceeded by `alert_share` of TRAIN rows;
    report on validation (and on the holdout only when asked)."""
    train, valid, hold = split(times, horizon * bar)
    m = _model(model).fit(x[train], y[train])
    score = m.predict_proba(x)[:, 1]
    cut = np.quantile(score[train], 1 - alert_share)
    parts = {"valid": valid, **({"holdout": hold} if open_holdout else {})}
    out = {"model": model, "threshold": float(cut)}
    for name, mask in parts.items():
        out[name] = score_alerts(score[mask] >= cut, y[mask], times[mask].reset_index(drop=True), symbols[mask],
                                 horizon, bar)
    out["_score"], out["_model"] = score, m
    return out


def log_holdout(what: dict) -> None:
    with open(HERE / "holdout_log.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"opened_at": datetime.now(timezone.utc).isoformat(), **what}) + "\n")
