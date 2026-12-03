"""Do the booms share anything, and can any of it be seen beforehand?

    python patterns.py     -> data/out/patterns.json

Part 1 compares the hour each boom (3 %+) started with every hour of the year.
Part 2 is an early-warning test fixed before running: from values known at the top of an hour, will a
3 %+ fast boom start in the next 4 hours? Fit on 2025-12..2026-07, judged once on 2026-08..11.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance

import context
import events

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "boom"))
import boom  # noqa: E402  (scoring helpers shared with the multi-coin study)

OUT = events.RAW.parent / "out"
BIG = 3.0
AHEAD_H = 4
TEST_FROM = pd.Timestamp("2026-08-01", tz="UTC")


def hourly_features(eth: pd.DataFrame, btc: pd.DataFrame, m: pd.DataFrame, funding: pd.Series,
                    releases: list) -> pd.DataFrame:
    """One row per hour; every value uses only data that existed at that moment."""
    e = eth.resample("1h", label="right", closed="left").agg(
        {"high": "max", "low": "min", "close": "last", "volume": "sum", "taker_buy": "sum"}).dropna()
    b = btc.resample("1h", label="right", closed="left").agg({"high": "max", "low": "min", "close": "last"}).dropna()
    rng = (e.high - e.low) / e.close
    f = pd.DataFrame(index=e.index)
    f["range_1h_x"] = rng / rng.rolling(168, min_periods=72).mean()
    f["range_24h_pct"] = (e.high.rolling(24).max() / e.low.rolling(24).min() - 1) * 100
    f["ret_24h_pct"] = (e.close / e.close.shift(24) - 1) * 100
    f["ret_1h_pct"] = (e.close / e.close.shift(1) - 1) * 100
    f["volume_1h_x"] = e.volume / e.volume.rolling(168, min_periods=72).mean()
    f["taker_buy_share_4h"] = e.taker_buy.rolling(4).sum() / e.volume.rolling(4).sum() * 100
    brng = ((b.high - b.low) / b.close).reindex(e.index)
    f["btc_range_1h_x"] = brng / brng.rolling(168, min_periods=72).mean()
    at = m[["oi", "long_short", "top_long_short", "taker_ratio"]].reindex(e.index, method="ffill", limit=12)
    f["oi_24h_pct"] = (at.oi / at.oi.shift(24) - 1) * 100
    f["oi_7d_pct"] = (at.oi / at.oi.shift(168) - 1) * 100
    f["long_short"] = at.long_short
    f["top_long_short"] = at.top_long_short
    f["taker_ratio_fut"] = at.taker_ratio
    f["funding_pct"] = funding.reindex(e.index, method="ffill") * 100
    f["hour_utc"] = e.index.hour
    f["weekend"] = (e.index.dayofweek >= 5).astype(int)
    next_release = np.full(len(e), 999.0)
    for at_time, _ in releases:  # the calendar is published in advance, so this is not look-ahead
        hours = (at_time - e.index).total_seconds() / 3600
        mask = (hours >= 0) & (hours < next_release)
        next_release[mask] = hours[mask]
    f["hours_to_us_release"] = np.minimum(next_release, 48)
    return f.replace([np.inf, -np.inf], np.nan)


def target(index: pd.DatetimeIndex, starts: pd.Series) -> np.ndarray:
    """1 when a boom starts in (t, t + AHEAD_H]."""
    s = np.sort(starts.values.astype("datetime64[ns]"))
    t = index.values.astype("datetime64[ns]")
    lo = np.searchsorted(s, t, side="right")
    hi = np.searchsorted(s, t + np.timedelta64(AHEAD_H, "h"), side="right")
    return (hi > lo).astype(float)


def compare(f: pd.DataFrame, starts: pd.Series) -> dict:
    """Feature values in the hour just before a boom against all hours."""
    before = f.reindex(starts.dt.floor("1h")).dropna(how="all")
    out = {}
    for col in f.columns:
        if col in ("hour_utc", "weekend", "hours_to_us_release"):
            continue
        allv, ev = f[col].dropna(), before[col].dropna()
        hi = allv.quantile(0.9)
        lo = allv.quantile(0.1)
        out[col] = {"median_all": round(float(allv.median()), 4), "median_before_boom": round(float(ev.median()), 4),
                    "booms_in_top_10pct": round(float((ev >= hi).mean()), 3),
                    "booms_in_bottom_10pct": round(float((ev <= lo).mean()), 3)}
    return out


def main() -> None:
    ev = pd.read_csv(OUT / "events.csv", parse_dates=["start_utc", "end_utc"])
    big = ev[ev.move_pct.abs() >= BIG]
    cal = context.releases()
    eth, btc = events.load("ETHUSDT", "5m"), events.load("BTCUSDT", "5m")
    f = hourly_features(eth, btc, context.metrics(), context.funding(), cal)
    starts = big.start_utc

    near = [context.near_release(r.start_utc, r.end_utc, cal) is not None for r in big.itertuples()]
    # the same test for random start times with the booms' own durations, so the two shares compare
    rng = np.random.default_rng(0)
    spans = (big.end_utc - big.start_utc).to_numpy()
    starts_r = pd.DatetimeIndex(rng.choice(f.index, 20_000))
    window_share = np.mean([context.near_release(t, t + pd.Timedelta(d), cal) is not None
                            for t, d in zip(starts_r, rng.choice(spans, 20_000))])
    gaps = starts.sort_values().diff().dt.total_seconds().div(3600)
    out = {
        "big_events": int(len(big)),
        "pump_dump": big.direction.value_counts().to_dict(),
        "start_hour_utc": starts.dt.hour.value_counts().sort_index().to_dict(),
        "weekday": starts.dt.day_name().value_counts().to_dict(),
        "share_started_12_to_17_utc": round(float(starts.dt.hour.between(12, 16).mean()), 3),
        "share_of_day_in_that_window": round(5 / 24, 3),
        "share_near_us_release": round(float(np.mean(near)), 3),
        "same_share_for_random_times": round(float(window_share), 4),
        "share_within_24h_of_previous": round(float((gaps <= 24).mean()), 3),
        "share_btc_moved_over_half_as_much": round(float((big.btc_move_pct / big.move_pct >= 0.55).mean()), 3),
        "median_oi_change_pct": {k: round(float(v), 2) for k, v in big.groupby("direction").oi_change_pct.median().items()},
        "share_oi_fell_3pct_or_more": round(float((big.oi_change_pct <= -3).mean()), 3),
        "before_vs_all_hours": compare(f, starts),
    }

    # early warning
    y = target(f.index, starts)
    ok = f.notna().all(axis=1).to_numpy()
    x, y, times = f[ok].reset_index(drop=True), y[ok], pd.Series(f.index[ok])
    train = (times < TEST_FROM - pd.Timedelta(hours=AHEAD_H)).to_numpy()
    test = (times >= TEST_FROM).to_numpy()
    calm = (x.range_1h_x < 1.0) & (x.volume_1h_x < 1.0) & (x.ret_1h_pct.abs() < 0.5)
    symbols = np.full(len(x), "ETH")
    warning = {"train_hours": int(train.sum()), "test_hours": int(test.sum())}
    for name in ("logistic", "trees"):
        model = boom._model(name)
        if name == "trees":
            model.set_params(min_samples_leaf=100)  # one coin, ~6000 train rows
        model.fit(x[train], y[train])
        if name == "trees":  # what is it leaning on? measured on TRAIN, descriptive only
            imp = permutation_importance(model, x[train], y[train], scoring="average_precision", n_repeats=3,
                                         random_state=0)
            warning["trees_leans_on"] = [[x.columns[i], round(float(imp.importances_mean[i]), 3)]
                                         for i in np.argsort(-imp.importances_mean)[:6]]
        score = model.predict_proba(x)[:, 1]
        cut = np.quantile(score[train], 0.95)
        for part, mask in (("all_hours", test), ("calm_hours_only", test & calm.to_numpy())):
            r = boom.score_alerts(score[mask] >= cut, y[mask], times[mask].reset_index(drop=True),
                                  symbols[mask], AHEAD_H, pd.Timedelta("1h"))
            warning[f"{name}_{part}"] = {k: r[k] for k in ("alerts", "alerts_per_day", "precision", "base_rate",
                                                          "lift", "lift_low", "recall")}
    single = f[ok].range_24h_pct.to_numpy()
    cut = np.quantile(single[train], 0.95)
    r = boom.score_alerts(single[test] >= cut, y[test], times[test].reset_index(drop=True), symbols[test],
                          AHEAD_H, pd.Timedelta("1h"))
    warning["simple_rule_wide_24h_range"] = {k: r[k] for k in ("alerts", "precision", "base_rate", "lift", "lift_low", "recall")}
    out["early_warning"] = warning
    (OUT / "patterns.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k not in ("before_vs_all_hours", "start_hour_utc")}, indent=1))
    for col, v in out["before_vs_all_hours"].items():
        print(f"{col:22} all {v['median_all']:>9} before {v['median_before_boom']:>9}  top10% {v['booms_in_top_10pct']:.0%}  bottom10% {v['booms_in_bottom_10pct']:.0%}")


if __name__ == "__main__":
    main()
