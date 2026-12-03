"""Record-only live watcher: the honest forward test of the market-data boom warning.

    python watch.py once     score the last closed hour, fill outcomes of older rows, append to the log
    python watch.py report   how the warnings have done so far

It never trades, never notifies and never changes the live agent. Public endpoints only. Run it once an
hour (or whenever); each hour is recorded once. An hour is judged 12 h later (4 h horizon + the 8 h the
slowest boom window needs).
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

import detector
import signals

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eth"))
import events  # noqa: E402

HERE = Path(__file__).resolve().parent
LOG = HERE / "data" / "watch" / "log.csv"
MODEL_CACHE = HERE / "data" / "watch" / "train.pkl"
HORIZON = 4
SPOT = "https://data-api.binance.vision/api/v3/klines?symbol={}&interval={}&limit=1000"
FUT = "https://fapi.binance.com"


SETTLE = pd.Timedelta(minutes=max(events.RULES[t][0] * events.RULES[t][3] for t in events.FAST))  # 8 h
REACH = pd.Timedelta("7D")  # older unjudged rows are left unjudged


def due(log: pd.DataFrame, now: pd.Timestamp) -> pd.Series:
    age = now - log.hour_utc
    return log.boom_within_4h.isna() & (age >= pd.Timedelta(hours=HORIZON) + SETTLE) & (age <= REACH)


def _get(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-client"}), timeout=90) as r:
        return json.loads(r.read())


def no_extras() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Empty smart-money and whale inputs: the watcher uses the market group only."""
    empty_time = pd.to_datetime([], utc=True)
    cot = pd.DataFrame({"public_from": empty_time, **{c: pd.Series(dtype=float) for c in
                        ["open_interest"] + [f"{w}_{s}" for w in ("asset_mgr", "lev_funds", "dealer") for s in ("long", "short")]}})
    chain = pd.DataFrame({c: pd.Series(dtype=float) for c in ("FlowInExNtv", "FlowOutExNtv", "SplyExNtv", "onchain_value_btc")},
                         index=empty_time)
    moves = pd.DataFrame({"time": pd.Series(empty_time), "net_btc": pd.Series(dtype=float), "internal": pd.Series(dtype=bool)})
    return cot, chain, moves


def market_features(candles: pd.DataFrame, m: pd.DataFrame, funding: pd.Series) -> pd.DataFrame:
    cot, chain, moves = no_extras()
    f, groups = signals.build(candles, m, funding, cot, chain, moves)
    return f[groups["market"]]


def train():
    """Fit on all history to 2026-11 with the same recipe as the study (logistic, top 3 %)."""
    if MODEL_CACHE.exists():
        return pd.read_pickle(MODEL_CACHE)
    x = market_features(signals.hourly_candles(), signals.metrics(), signals.funding())
    x = x[x.index >= detector.FIRST]
    ev = detector.events_big()
    y, _ = detector.targets(x.index, ev.start_utc, np.where(ev.direction == "PUMP", 1, -1), HORIZON)
    model = detector._filled_logistic(x).fit(x, y)
    bundle = {"model": model, "cut": float(np.quantile(model.predict_proba(x)[:, 1], 1 - detector.SHARE)),
              "columns": list(x.columns), "base_rate": float(y.mean()), "trained_to": str(x.index[-1])}
    MODEL_CACHE.parent.mkdir(parents=True, exist_ok=True)
    pd.to_pickle(bundle, MODEL_CACHE)
    return bundle


def klines(tf: str, symbol: str = "BTCUSDT", start: pd.Timestamp | None = None, get=_get, pause: float = 0.2) -> pd.DataFrame:
    """Closed candles by open time: the last 1000, or everything from `start`."""
    url = SPOT.format(symbol, tf)
    if start is None:
        rows = get(url)
    else:
        rows, since = [], int(start.timestamp() * 1000)
        while True:
            page = get(f"{url}&startTime={since}")
            rows += page
            if len(page) < 1000:
                break
            since = page[-1][0] + 1
            time.sleep(pause)
    rows = rows[:-1]  # the last one is still forming
    d = pd.DataFrame([[r[0], r[1], r[2], r[3], r[4], r[5], r[7], r[8], r[9]] for r in rows],
                     columns=["t", "open", "high", "low", "close", "volume", "quote", "trades", "taker_buy"]).astype(float)
    d.index = pd.to_datetime(d.t.astype("int64"), unit="ms", utc=True)
    return d.drop(columns="t")


def live_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    candles = klines("1h")[["high", "low", "close", "volume", "quote", "trades", "taker_buy"]]
    candles.index = candles.index + pd.Timedelta("1h")
    oi = _get(f"{FUT}/futures/data/openInterestHist?symbol=BTCUSDT&period=1h&limit=500")
    m = pd.DataFrame({"oi": [float(r["sumOpenInterest"]) for r in oi]},
                     index=pd.to_datetime([r["timestamp"] for r in oi], unit="ms", utc=True))
    m["top_ls"] = m["all_ls"] = m["taker_ratio"] = np.nan
    rows = _get(f"{FUT}/fapi/v1/fundingRate?symbol=BTCUSDT&limit=200")
    fund = pd.Series([float(r["fundingRate"]) for r in rows],
                     index=pd.to_datetime([r["fundingTime"] for r in rows], unit="ms", utc=True))
    return candles.asfreq("1h"), m, fund


def booms(since: pd.Timestamp, threshold: float = detector.BIG, symbol: str = "BTCUSDT") -> pd.DataFrame:
    """Fast booms of at least `threshold` % from `since` on, found exactly as in the study
    (columns start_utc, direction)."""
    found = []
    for tf in events.FAST:
        start = since - pd.Timedelta(minutes=500 * events.RULES[tf][3])  # volatility lookback
        found += events.find(klines(tf, symbol, start)[["open", "high", "low", "close", "volume", "taker_buy"]], tf)
    big = [(e["start_utc"], e["direction"]) for e in events.cluster(found) if abs(e["move_pct"]) >= threshold]
    out = pd.DataFrame(big, columns=["start_utc", "direction"]).astype({"start_utc": "datetime64[ns, UTC]"})
    return out[out.start_utc >= since].reset_index(drop=True)


def once() -> None:
    bundle = train()
    candles, m, fund = live_inputs()
    x = market_features(candles, m, fund)[bundle["columns"]]
    at = x.index[-1]
    score = float(bundle["model"].predict_proba(x.iloc[[-1]])[0, 1])
    log = pd.read_csv(LOG, parse_dates=["hour_utc"]) if LOG.exists() else pd.DataFrame(
        columns=["hour_utc", "score", "warning", "price", "boom_within_4h"])
    if not (log.hour_utc == at).any():
        log.loc[len(log)] = [at, round(score, 5), int(score >= bundle["cut"]), float(candles.close.iloc[-1]), np.nan]
    ready = due(log, pd.Timestamp.now(tz="UTC"))
    if ready.any():
        starts = booms(log.hour_utc[ready].min()).start_utc
        for i in log.index[ready]:
            t = log.at[i, "hour_utc"]
            log.at[i, "boom_within_4h"] = int(((starts > t) & (starts <= t + pd.Timedelta(hours=HORIZON))).any())
    LOG.parent.mkdir(parents=True, exist_ok=True)
    log.to_csv(LOG, index=False)
    print(f"{at:%Y-%m-%d %H:%M} UTC  score {score:.3f} (warning at {bundle['cut']:.3f}): "
          f"{'WARNING: 3%+ move may start in 4h (measured, not advice)' if score >= bundle['cut'] else 'no warning'}")


def report() -> None:
    if not LOG.exists():
        print("no records yet")
        return
    log = pd.read_csv(LOG, parse_dates=["hour_utc"])
    done = log.dropna(subset=["boom_within_4h"])
    warned = done[done.warning == 1]
    print(f"hours recorded {len(log)}, judged {len(done)}, warnings judged {len(warned)}")
    if len(done):
        print(f"boom within 4h: after a warning {warned.boom_within_4h.mean() if len(warned) else float('nan'):.1%}, "
              f"any hour {done.boom_within_4h.mean():.1%}")
    if len(warned) < 30:
        print("fewer than 30 judged warnings: no conclusion yet")


if __name__ == "__main__":
    {"once": once, "report": report}[sys.argv[1]]()
