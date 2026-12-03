"""Forward test of the two frozen candidates (PLAN.md). RECORD ONLY: neither passed its 2025-26 test,
so nothing here alerts, trades or touches the live agent. Public endpoints only.

    python shadow.py check    live pipeline == training table? (a day of November 2026)
    python shadow.py once     score every closed hour not yet recorded (up to 7 days back), judge old ones
    python shadow.py report   how the two have done on hours they never saw
"""
from __future__ import annotations

import sys
import time

import numpy as np
import pandas as pd

import lab  # sets the research paths
import features
import watch

DATA = lab.HERE / "data" / "shadow"
LOG, MODELS = DATA / "log.csv", DATA / "models.pkl"
BACKFILL = pd.Timedelta("7D")
TRAINED_TO = pd.Timestamp("2026-12-01", tz="UTC")
FUT = "https://fapi.binance.com"
RATIOS = (("openInterestHist", "sumOpenInterest", "oi"), ("topLongShortPositionRatio", "longShortRatio", "top_ls"),
          ("globalLongShortAccountRatio", "longShortRatio", "all_ls"), ("takerlongshortRatio", "buySellRatio", "taker_ratio"))
COLUMNS = ["hour_utc", "coin", "recorded_utc", "w_score", "w_warn", "rule_warn", "p_up", "sure", "rule_up", "w_boom", "way"]


def train() -> dict:
    """The frozen recipe on everything up to 2026-11."""
    if MODELS.exists():
        return pd.read_pickle(MODELS)
    d = pd.read_pickle(lab.TABLE).reset_index(drop=True)
    y = d["_sy4"].to_numpy(float)
    base, pos = lab.columns(("base",)), lab.columns(lab.SETS["E3 +positioning"])
    ok = ~np.isnan(y)
    w = lab.maker("trees")().fit(d.loc[ok, base], y[ok])
    way = d["_way4"].to_numpy(float)
    booms, up = way != 0, way == 1
    dm = lab.maker("logistic")().fit(d.loc[booms, pos], up[booms])
    rules = lab.way_rules(d)
    bundle = {"w": w, "w_cut": float(np.quantile(w.predict_proba(d.loc[ok, base])[:, 1], 1 - lab.SHARE)),
              "rule_cut": float(np.nanquantile(d.rv_4h_x, 1 - lab.SHARE)),  # the best simple rule for this target
              "d": dm, "sure": float(np.quantile(np.abs(dm.predict_proba(d.loc[booms, pos])[:, 1] - 0.5), 0.7)),
              "rule_way": max(rules, key=lambda k: (rules[k][booms] == up[booms]).mean()),
              "thresholds": lab.detect.thresholds()}
    DATA.mkdir(parents=True, exist_ok=True)
    pd.to_pickle(bundle, MODELS)
    return bundle


def positioning(symbol: str, start: pd.Timestamp, end: pd.Timestamp, get=watch._get, pause: float = 0.3) -> pd.DataFrame:
    """Futures ratios every 5 min, indexed by when the training data would have known them."""
    step = pd.Timedelta("5min") * 500
    columns = {}
    for path, field, name in RATIOS:
        got, a = {}, start
        while a < end:
            b = min(a + step, end)
            for r in get(f"{FUT}/futures/data/{path}?symbol={symbol}&period=5m&limit=500"
                         f"&startTime={int(a.timestamp() * 1000)}&endTime={int(b.timestamp() * 1000) - 1}"):
                got[int(r["timestamp"])] = float(r[field])
            a = b
            time.sleep(pause)
        s = pd.Series(got, dtype=float).sort_index()
        s.index = pd.to_datetime(s.index, unit="ms", utc=True) + pd.Timedelta("10min" if name == "taker_ratio" else "5min")
        columns[name] = s
    return pd.DataFrame(columns).sort_index()


def inputs(coin: str, since: pd.Timestamp, now: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(features, hourly candles) for closed hours, with enough history for the 30-day windows."""
    symbol = f"{coin}USDT"
    five = watch.klines("5m", symbol, since - pd.Timedelta("38D"))
    m = positioning(symbol, since - pd.Timedelta("8D"), now)
    rows = watch._get(f"{FUT}/fapi/v1/fundingRate?symbol={symbol}&limit=200")
    fund = pd.Series([float(r["fundingRate"]) for r in rows],
                     index=pd.to_datetime([r["fundingTime"] for r in rows], unit="ms", utc=True))
    f = features.coin_features(five, m, fund, pd.Series(dtype=float, index=pd.DatetimeIndex([], tz="UTC")))
    h = five.resample("1h", label="right", closed="left").agg({"high": "max", "low": "min", "close": "last"})
    closed = now.floor("h")
    return f[f.index <= closed], h[h.index <= closed]


def way_of(booms: pd.DataFrame, t: pd.Timestamp) -> int:
    inside = booms[(booms.start_utc > t) & (booms.start_utc <= t + pd.Timedelta("4h"))].sort_values("start_utc")
    return 0 if inside.empty else (1 if inside.direction.iloc[0] == "PUMP" else -1)


def check() -> None:
    table = pd.read_pickle(lab.TABLE)
    since = pd.Timestamp("2026-11-30", tz="UTC")
    cols = lab.columns(lab.SETS["E3 +positioning"]) + ["rv_4h_x"]
    for coin in lab.COINS:
        f, _ = inputs(coin, since, pd.Timestamp.now(tz="UTC"))
        mine = table[(table._coin == coin) & (table._time >= since)].set_index("_time")[cols]
        live = f.reindex(mine.index)[cols].astype("float32")
        diff = ((live - mine).abs() / (mine.abs() + 0.05)).max()
        print(f"{coin}: {len(mine)} hours, columns differing by more than 2 %: "
              f"{ {k: round(float(v), 3) for k, v in diff[diff > 0.02].items()} or 'none'}, "
              f"missing live values: {int(live.isna().sum().sum() - mine.isna().sum().sum())}", flush=True)


def once() -> None:
    bundle = train()
    now = pd.Timestamp.now(tz="UTC")
    base, pos = lab.columns(("base",)), lab.columns(lab.SETS["E3 +positioning"])
    log = (pd.read_csv(LOG, parse_dates=["hour_utc", "recorded_utc"]) if LOG.exists()
           else pd.DataFrame(columns=COLUMNS))
    for coin in lab.COINS:
        mine = log[log.coin == coin]
        first = TRAINED_TO if mine.empty else mine.hour_utc.max() + pd.Timedelta("1h")
        first = max(first, (now - BACKFILL).ceil("h"))
        waiting = mine[(mine.w_boom.isna() | mine.way.isna()) & (mine.hour_utc >= now - BACKFILL)] if len(mine) else mine
        f, h = inputs(coin, min([first, *waiting.hour_utc]), now)
        rows = f[f.index >= first]
        if len(rows):
            p = bundle["d"].predict_proba(rows[pos])[:, 1]
            p[rows[pos].isna().any(axis=1).to_numpy()] = np.nan  # no guessing from missing inputs
            w = bundle["w"].predict_proba(rows[base])[:, 1]
            new = pd.DataFrame({
                "hour_utc": rows.index, "coin": coin, "recorded_utc": now, "w_score": w.round(5),
                "w_warn": (w >= bundle["w_cut"]).astype(int),
                "rule_warn": (rows.rv_4h_x >= bundle["rule_cut"]).astype(int).to_numpy(),
                "p_up": p.round(5), "sure": (np.abs(p - 0.5) >= bundle["sure"]).astype(int),
                "rule_up": lab.way_rules(rows)[bundle["rule_way"]].astype(int), "w_boom": np.nan, "way": np.nan})
            log = new if log.empty else pd.concat([log, new], ignore_index=True)
        y, _ = features.surprise_labels(h, 4)
        recent = (log.coin == coin) & (log.hour_utc >= now - BACKFILL)
        for i in log.index[recent & log.w_boom.isna()]:
            log.at[i, "w_boom"] = y.get(log.at[i, "hour_utc"], np.nan)
        ready = recent & log.way.isna() & (now - log.hour_utc >= pd.Timedelta("4h") + watch.SETTLE)
        if ready.any():
            found = watch.booms(log.hour_utc[ready].min(), bundle["thresholds"][coin], f"{coin}USDT")
            for i in log.index[ready]:
                log.at[i, "way"] = way_of(found, log.at[i, "hour_utc"])
        last = log[log.coin == coin].iloc[-1]
        print(f"{coin} {last.hour_utc:%m-%d %H:%M} UTC  W {last.w_score:.3f} (line {bundle['w_cut']:.3f})  "
              f"D p(up) {last.p_up:.2f}  recorded {len(rows)} new hours", flush=True)
    DATA.mkdir(parents=True, exist_ok=True)
    log.sort_values(["coin", "hour_utc"]).to_csv(LOG, index=False)
    print("Record only, unproven models: not advice.")


def report() -> None:
    if not LOG.exists():
        print("no records yet")
        return
    log = pd.read_csv(LOG, parse_dates=["hour_utc", "recorded_utc"]).sort_values(["coin", "hour_utc"])
    late = (log.recorded_utc > log.hour_utc + pd.Timedelta("4h")).mean()
    print(f"hours recorded {len(log)} ({late:.0%} scored after their 4 h had passed; the models were frozen before all of them)")
    done = log.dropna(subset=["w_boom"])
    for name, col in (("W model", "w_warn"), ("W simple rule", "rule_warn")):
        fire = lab.boom.decluster(done[col].to_numpy(bool), done.coin.to_numpy(), 4)
        hit = done.w_boom[fire].mean() if fire.any() else float("nan")
        base = done.w_boom.mean() if len(done) else float("nan")
        print(f"{name:14} warnings {int(fire.sum()):4}  right {hit:.1%}  (any hour {base:.1%})"
              + ("  - fewer than 30: no conclusion" if fire.sum() < 30 else ""))
    judged = log[log.way.isin([1, -1]) & log.p_up.notna()]
    for name, part in (("D all booms", judged), ("D sure only", judged[judged.sure == 1])):
        if len(part):
            up = part.way == 1
            print(f"{name:14} n {len(part):4}  model {((part.p_up > 0.5) == up).mean():.1%}  "
                  f"rule {((part.rule_up == 1) == up).mean():.1%}" + ("  - fewer than 100: no conclusion" if len(part) < 100 else ""))
        else:
            print(f"{name:14} no judged booms yet")


if __name__ == "__main__":
    {"check": check, "once": once, "report": report}[sys.argv[1]]()
