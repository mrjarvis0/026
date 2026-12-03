"""Walk-forward early-warning test and event studies (PREREGISTRATION.md).

    python detector.py valid    -> data/out/detector_valid.json
    python detector.py test     -> data/out/detector_test.json   (once; logged)
    python detector.py studies  -> data/out/studies.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import signals

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "boom"))
import boom  # noqa: E402  (decluster / interval / model helpers)

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "out"
BIG = 3.0
SHARE = 0.03
FOLDS = (2022, 2023, 2024)
TEST_FROM = pd.Timestamp("2025-01-01", tz="UTC")
FIRST = pd.Timestamp("2020-09-15", tz="UTC")  # futures metrics start
SETS = (("market",), ("market", "smart"), ("market", "smart", "whale"))


def events_big() -> pd.DataFrame:
    e = pd.read_csv(OUT / "events.csv", parse_dates=["start_utc", "end_utc"])
    return e[e.move_pct.abs() >= BIG].sort_values("start_utc")


def targets(index: pd.DatetimeIndex, starts: pd.Series, direction: np.ndarray, horizon: int) -> tuple[np.ndarray, np.ndarray]:
    """y = a boom starts in (t, t + horizon h]; way = +1/-1 of the first such boom, 0 if none."""
    s = starts.values.astype("datetime64[ns]")
    t = index.values.astype("datetime64[ns]")
    lo = np.searchsorted(s, t, side="right")
    hi = np.searchsorted(s, t + np.timedelta64(horizon, "h"), side="right")
    y = (hi > lo).astype(int)
    way = np.where(y == 1, direction[np.minimum(lo, len(s) - 1)], 0)
    return y, way


def alerts(score: np.ndarray, cut: float, horizon: int) -> np.ndarray:
    return boom.decluster(score >= cut, np.full(len(score), "BTC"), horizon)


def evaluate(f: pd.DataFrame, cols: list[str], y: np.ndarray, way: np.ndarray, train: np.ndarray, test: np.ndarray,
             kind: str, horizon: int) -> dict:
    x = f[cols]
    model = boom._model(kind)
    if kind == "trees":
        model.set_params(min_samples_leaf=200)
        model.fit(x[train], y[train])
    else:
        model = _filled_logistic(x[train])
        model.fit(x[train], y[train])
    cut = np.quantile(model.predict_proba(x[train])[:, 1], 1 - SHARE)
    score = model.predict_proba(x[test])[:, 1]
    fire = alerts(score, cut, horizon)
    days = f.index[test].floor("D").to_numpy()
    yt = y[test]
    low, high = boom._interval(yt[fire].astype(float), days[fire])
    way_model = boom._model(kind) if kind == "trees" else _filled_logistic(x[train & (way != 0)])
    if kind == "trees":
        way_model.set_params(min_samples_leaf=100)
    way_model.fit(x[train & (way != 0)], (way[train & (way != 0)] == 1).astype(int))
    booms = test & (way != 0)
    right = (way_model.predict(x[booms]) == (way[booms] == 1)).astype(float)
    wlow, whigh = boom._interval(right, f.index[booms].floor("D").to_numpy())
    return {"alerts": int(fire.sum()), "precision": float(yt[fire].mean()) if fire.any() else None,
            "precision_ci": [low, high], "base_rate": float(yt.mean()),
            "recall": float(pd.Series(fire.astype(float)).rolling(horizon, min_periods=1).max().to_numpy()[yt == 1].mean()),
            "direction_accuracy": float(right.mean()) if booms.any() else None, "direction_ci": [wlow, whigh],
            "_fire": fire, "_y": yt, "_days": days}


def _filled_logistic(sample: pd.DataFrame):
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=0.1, max_iter=1000))


def paired_gain(a: dict, b: dict, seed: int = 0) -> dict:
    """precision(b) - precision(a), resampling the same days for both."""
    days = a["_days"]
    uniq, inverse = np.unique(days, return_inverse=True)
    n = len(uniq)
    counts = []
    for r in (a, b):
        hits = np.bincount(inverse, weights=(r["_fire"] & (r["_y"] == 1)).astype(float), minlength=n)
        fired = np.bincount(inverse, weights=r["_fire"].astype(float), minlength=n)
        counts.append((hits, fired))
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, n, (4000, n))
    diff = []
    for p in picks:
        pa = counts[0][0][p].sum() / max(counts[0][1][p].sum(), 1)
        pb = counts[1][0][p].sum() / max(counts[1][1][p].sum(), 1)
        diff.append(pb - pa)
    return {"gain": float((b["precision"] or 0) - (a["precision"] or 0)),
            "ci": [float(np.quantile(diff, 0.025)), float(np.quantile(diff, 0.975))]}


def public(r: dict) -> dict:
    return {k: v for k, v in r.items() if not k.startswith("_")}


def fold_line(x: dict) -> str:
    pct = lambda v: "-" if v is None else f"{v:.0%}"
    return (f"{x['year']} alerts={x['alerts']} right={pct(x['precision'])} base={pct(x['base_rate'])} "
            f"way={pct(x['direction_accuracy'])}")


def run(part: str) -> None:
    f, groups, _ = signals.load_all()
    f = f[f.index >= FIRST]
    ev = events_big()
    direction = np.where(ev.direction == "PUMP", 1, -1)
    result: dict = {"rows": int(len(f)), "features": groups}
    for horizon in (4, 24):
        y, way = targets(f.index, ev.start_utc, direction, horizon)
        gap = pd.Timedelta(hours=horizon)
        if part == "valid":
            block: dict = {}
            for kind in ("logistic", "trees"):
                for names in SETS:
                    cols = [c for g in names for c in groups[g]]
                    folds = []
                    for year in FOLDS:
                        start = pd.Timestamp(f"{year}-01-01", tz="UTC")
                        train = (f.index < start - gap)
                        test = (f.index >= start) & (f.index < pd.Timestamp(f"{year + 1}-01-01", tz="UTC"))
                        folds.append({"year": year, **public(evaluate(f, cols, y, way, np.asarray(train), np.asarray(test), kind, horizon))})
                    key = f"{kind}:{'+'.join(names)}"
                    block[key] = folds
                    print(f"{horizon:2}h {key:30}", " | ".join(fold_line(x) for x in folds), flush=True)
            result[f"{horizon}h"] = block
        else:
            chosen = json.loads((OUT / "detector_valid.json").read_text())
            full = "market+smart+whale"
            mean = {k: np.mean([x["precision"] or 0 for x in chosen[f"{horizon}h"][f"{k}:{full}"]]) for k in ("logistic", "trees")}
            kind = max(mean, key=mean.get)
            train = np.asarray(f.index < TEST_FROM - gap)
            test = np.asarray(f.index >= TEST_FROM)
            res = {"+".join(n): evaluate(f, [c for g in n for c in groups[g]], y, way, train, test, kind, horizon) for n in SETS}
            block = {"model": kind, "sets": {k: public(v) for k, v in res.items()},
                     "smart_gain": paired_gain(res["market"], res["market+smart"]),
                     "whale_gain": paired_gain(res["market+smart"], res[full])}
            top = res[full]
            enough = top["alerts"] >= 30
            block["verdict"] = {
                "warning": "not enough evidence" if not enough else "pass" if top["precision_ci"][0] >= 2 * top["base_rate"] else "fail",
                "smart_money_helps": "pass" if block["smart_gain"]["ci"][0] > 0 else "fail",
                "whales_help": "pass" if block["whale_gain"]["ci"][0] > 0 else "fail",
                "direction": "pass" if top["direction_ci"][0] > 0.5 else "fail"}
            result[f"{horizon}h"] = block
            print(horizon, "h", kind, json.dumps({k: {m: v[m] for m in ('alerts', 'precision', 'precision_ci', 'base_rate', 'direction_accuracy')}
                                                  for k, v in block["sets"].items()}, default=float))
            print("   gains", block["smart_gain"], block["whale_gain"])
            print("   VERDICT", block["verdict"], flush=True)
    if part == "test":
        with open(HERE / "holdout_log.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"opened_at": datetime.now(timezone.utc).isoformat(), "period": "2025-01..2026-11"}) + "\n")
    (OUT / f"detector_{part}.json").write_text(json.dumps(result, indent=1, default=float), encoding="utf-8")


def unusual(series: pd.Series, q: float, high: bool, days: int = 180) -> np.ndarray:
    """True where the value is beyond the q-quantile of the PRECEDING `days` (no hindsight)."""
    past = series.rolling(24 * days, min_periods=24 * 60).quantile(q if high else 1 - q).shift(1)
    return ((series > past) if high else (series < past)).to_numpy()


def studies() -> None:
    """After an unusual smart-money or whale hour, is a boom more likely than at any hour?"""
    f, _, _ = signals.load_all()
    f = f[f.index >= FIRST]
    ev = events_big()
    direction = np.where(ev.direction == "PUMP", 1, -1)
    y, way = targets(f.index, ev.start_utc, direction, 24)
    days = f.index.floor("D").to_numpy()
    base, up_base = float(y.mean()), float((way == 1).sum() / max((way != 0).sum(), 1))

    def study(mask: np.ndarray) -> dict:
        mask = mask & ~np.isnan(y.astype(float))
        n_days = len(np.unique(days[mask]))
        if n_days < 20:
            return {"days": int(n_days), "note": "too few days"}
        low, high = boom._interval(y[mask].astype(float), days[mask])
        with_boom = mask & (way != 0)
        return {"hours": int(mask.sum()), "days": int(n_days), "boom_in_24h": round(float(y[mask].mean()), 3),
                "ci": [round(low, 3), round(high, 3)], "base": round(base, 3),
                "differs": bool(low > base or high < base),
                "up_share_of_booms": round(float((way[with_boom] == 1).mean()), 3) if with_boom.any() else None,
                "up_share_base": round(up_base, 3)}

    def top(col):
        return unusual(f[col], 0.95, high=True)

    def bottom(col):
        return unusual(f[col], 0.95, high=False)

    out = {
        "whale moves out (500+ BTC) in last 6h": study((f.whale_out_6h > 0).to_numpy()),
        "whale moves in (500+ BTC) in last 6h": study((f.whale_in_6h > 0).to_numpy()),
        "many whale moves in 24h (top 5%)": study(top("whale_moves_24h")),
        "very big average trade size (top 5%)": study(top("trade_size_x")),
        "exchange inflow spike (top 5%)": study(top("exch_inflow_x")),
        "exchange netflow very positive (top 5%)": study(top("exch_netflow_z")),
        "exchange netflow very negative (bottom 5%)": study(bottom("exch_netflow_z")),
        "top traders very long (top 5%)": study(top("top_trader_ls")),
        "top traders very short (bottom 5%)": study(bottom("top_trader_ls")),
        "CME asset managers very net long (top 5%)": study(top("cot_asset_mgr_net")),
        "CME leveraged funds very net short (bottom 5%)": study(bottom("cot_lev_funds_net")),
        "on-chain value moved spike (top 5%)": study(top("onchain_value_x")),
        "market already volatile (range top 5%)": study(top("range_1h_x")),
    }
    out["_tests_run"] = len(out)
    (OUT / "studies.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"base: boom within 24h at any hour {base:.1%}; up share {up_base:.0%}")
    for k, v in out.items():
        if isinstance(v, dict):
            print(f"  {k:48} {v}")


if __name__ == "__main__":
    {"valid": lambda: run("valid"), "test": lambda: run("test"), "studies": studies}[sys.argv[1]]()
