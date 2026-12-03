"""The experiments in PLAN.md, on development years 2023 and 2024 only.

    python lab.py data      build the five-coin hourly table once (data/table.pkl)
    python lab.py run       E0..E7 on the "big move" target
    python lab.py target    E8: volatility-adjusted target
    python lab.py way       E9: direction
Every result is appended to data/experiments.jsonl, so the number tried is on record.
"""
from __future__ import annotations

import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), *(str(HERE.parent / p) for p in ("btc", "eth", "boom", "master"))]
import boom  # noqa: E402
import detect  # noqa: E402
import detector  # noqa: E402
import signals  # noqa: E402
import study  # noqa: E402
from fetch import COINS  # noqa: E402

import dvol  # noqa: E402
import features  # noqa: E402

TABLE = HERE / "data" / "table.pkl"
LOG = HERE / "data" / "experiments.jsonl"
HORIZONS = (4, 24)
SHARE = 0.03
YEARS = (2023, 2024)
DEV_END = pd.Timestamp("2025-01-01", tz="UTC")


def five_minute(coin: str) -> pd.DataFrame:
    frames = []
    for path in sorted(study.root(coin).glob(f"spot/*/klines/{coin}USDT/5m/*.zip")):
        with zipfile.ZipFile(path) as z:
            frames.append(pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), header=None, usecols=[0, 1, 2, 3, 4, 5, 7, 8, 9]))
    d = pd.concat(frames, ignore_index=True)
    d.columns = ["t", "open", "high", "low", "close", "volume", "quote", "trades", "taker_buy"]
    d.index = pd.to_datetime(d.t.where(d.t < 10**14, d.t // 1000), unit="ms", utc=True)
    d = d.drop(columns="t")[~d.index.duplicated()].sort_index()
    return d[(d.index >= study.START) & (d.index < study.END)]


def build() -> None:
    limits = detect.thresholds()
    iv = {c: dvol.load(c) for c in ("BTC", "ETH")}
    frames, extra = {}, {}
    for coin in COINS:
        five = five_minute(coin)
        _, m, fund = detect.inputs(coin)
        m = m.set_axis(m.index + pd.Timedelta("5min"))  # a metrics row is published after its stamp
        frames[coin] = features.coin_features(five, m, fund, iv.get(coin, iv["BTC"]))
        hourly = five.resample("1h", label="right", closed="left").agg({"high": "max", "low": "min", "close": "last"})
        ev = study.read(coin, "events")
        ev = ev[ev.move_pct.abs() >= limits[coin]].sort_values("start_utc")
        cols = {}
        for h in HORIZONS:
            y, way = detector.targets(hourly.index, ev.start_utc, np.where(ev.direction == "PUMP", 1, -1), h)
            sy, sway = features.surprise_labels(hourly, h)
            cols.update({f"_y{h}": y, f"_way{h}": way, f"_sy{h}": sy.to_numpy(), f"_sway{h}": sway.to_numpy()})
        extra[coin] = pd.DataFrame(cols, index=hourly.index)
        print(coin, len(frames[coin]), "hours, big-move rate 4h", f"{cols['_y4'].mean():.2%}", flush=True)
    frames = features.add_cross(frames)
    parts = []
    for coin in COINS:
        x = frames[coin].astype("float32").join(extra[coin])
        x["_coin"], x["_time"] = coin, x.index
        parts.append(x.reset_index(drop=True))
    pd.concat(parts, ignore_index=True).to_pickle(TABLE)


def masks(time: pd.Series, start: pd.Timestamp, end: pd.Timestamp, horizon: int) -> tuple[np.ndarray, np.ndarray]:
    return ((time < start - pd.Timedelta(hours=horizon)).to_numpy(), ((time >= start) & (time < end)).to_numpy())


def scores(d: pd.DataFrame, y: np.ndarray, cols: list[str], make, start: pd.Timestamp, end: pd.Timestamp,
           horizon: int, retrain: str | None = None):
    """Score [start, end). Returns (score, cut): cut[i] is the top-3 % level of the TRAINING scores of
    the model that scored row i. `retrain` = "QS" refits at every quarter."""
    edges = [start, end] if retrain is None else [*pd.date_range(start, end, freq=retrain, inclusive="left"), end]
    score, cut = np.full(len(d), np.nan), np.full(len(d), np.nan)
    for a, b in zip(edges[:-1], edges[1:]):
        train, judge = masks(d._time, a, b, horizon)
        train = train & ~np.isnan(y)  # pandas hands out read-only arrays
        model = make().fit(d.loc[train, cols], y[train])
        level = np.quantile(model.predict_proba(d.loc[train, cols])[:, 1], 1 - SHARE)
        score[judge] = model.predict_proba(d.loc[judge, cols])[:, 1]
        cut[judge] = level
    return score, cut


def judge(d: pd.DataFrame, y: np.ndarray, score: np.ndarray, cut: np.ndarray, mask: np.ndarray, horizon: int) -> dict:
    from sklearn.metrics import average_precision_score
    mask = mask & ~np.isnan(y)
    sub = d[mask]
    fire = boom.decluster(score[mask] >= cut[mask], sub._coin.to_numpy(), horizon)
    yt = y[mask]
    return {"ap": float(average_precision_score(yt, np.nan_to_num(score[mask]))), "base": float(yt.mean()),
            "alerts": int(fire.sum()), "precision": float(yt[fire].mean()) if fire.any() else 0.0,
            "_fire": fire, "_y": yt, "_days": sub._time.dt.floor("D").to_numpy()}


def baseline(d: pd.DataFrame, horizon: int, start: pd.Timestamp) -> tuple[np.ndarray, np.ndarray]:
    """The rule to beat: widest 24 h range, level taken from the past only."""
    score = d.range_24h.to_numpy(float)
    train = (d._time < start - pd.Timedelta(hours=horizon)).to_numpy()
    return score, np.full(len(d), np.nanquantile(score[train], 1 - SHARE))


def year(y: int) -> tuple[pd.Timestamp, pd.Timestamp]:
    return pd.Timestamp(f"{y}-01-01", tz="UTC"), pd.Timestamp(f"{y + 1}-01-01", tz="UTC")


SIMPLE = (("range_24h", 1), ("range_24h", -1), ("rv_ratio_1d_30d", 1), ("rv_ratio_1d_30d", -1),
          ("range_1h_x", 1), ("volume_x", 1), ("rv_4h_x", 1))


def best_simple(d: pd.DataFrame, y: np.ndarray, horizon: int, start: pd.Timestamp) -> tuple[np.ndarray, np.ndarray]:
    """The single-number rule with the best AP on the training rows (sign included)."""
    from sklearn.metrics import average_precision_score
    train = (d._time < start - pd.Timedelta(hours=horizon)).to_numpy() & ~np.isnan(y)
    column = lambda c, sign: sign * np.nan_to_num(d[c].to_numpy(float), nan=1.0)
    score = max((column(*rule) for rule in SIMPLE), key=lambda s: average_precision_score(y[train], s[train]))
    return score, np.full(len(d), np.quantile(score[train], 1 - SHARE))


def compare(name: str, d: pd.DataFrame, y: np.ndarray, per_year: dict, horizon: int, target: str) -> dict:
    """per_year[year] = (score, cut). Applies the adoption rule of PLAN.md against the simple rule:
    24h range for the "big" target, the best single-number rule for "surprise"."""
    folds, simple = [], []
    for yr, (score, cut) in per_year.items():
        start, end = year(yr)
        mine = ((d._time >= start) & (d._time < end)).to_numpy()
        folds.append(judge(d, y, score, cut, mine, horizon))
        rule = baseline(d, horizon, start) if target == "big" else best_simple(d, y, horizon, start)
        simple.append(judge(d, y, *rule, mine, horizon))
    pool = lambda rs: {**{k: np.concatenate([r[k] for r in rs]) for k in ("_fire", "_y", "_days")},
                       "precision": float(sum(r["precision"] * r["alerts"] for r in rs) / max(sum(r["alerts"] for r in rs), 1))}
    gain = detector.paired_gain(pool(simple), pool(folds))
    out = {"name": name, "target": target, "horizon": horizon,
           "years": {str(yr): {"ap": r["ap"], "simple_ap": s["ap"], "precision": r["precision"],
                               "simple_precision": s["precision"], "alerts": r["alerts"], "base": r["base"]}
                     for yr, r, s in zip(per_year, folds, simple)},
           "gain": gain["gain"], "gain_ci": gain["ci"],
           "better": bool(all(r["ap"] > s["ap"] for r, s in zip(folds, simple)) and gain["ci"][0] > 0)}
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(out) + "\n")
    y3, y4 = (out["years"][str(v)] for v in YEARS)
    print(f"{target:8} {horizon:2}h {name:24} AP {y3['ap']:.3f}/{y4['ap']:.3f} (rule {y3['simple_ap']:.3f}/{y4['simple_ap']:.3f}) "
          f"top3% {y3['precision']:.1%}/{y4['precision']:.1%} (rule {y3['simple_precision']:.1%}/{y4['simple_precision']:.1%}) "
          f"gain {out['gain']:+.1%} [{gain['ci'][0]:+.1%},{gain['ci'][1]:+.1%}] {'BETTER' if out['better'] else ''}", flush=True)
    return out


SETS = {"E0 base": ("base",), "E1 +har": ("base", "har"), "E2 +flow": ("base", "flow"),
        "E3 +positioning": ("base", "positioning"), "E4 +cross": ("base", "cross"), "E5 +dvol": ("base", "dvol"),
        "all": tuple(features.GROUPS)}


def columns(groups: tuple[str, ...]) -> list[str]:
    return [c for g in groups for c in features.GROUPS[g]]


def maker(kind: str):
    def trees():
        m = boom._model("trees")
        m.set_params(min_samples_leaf=500)
        return m

    logistic = lambda: detector._filled_logistic(None)
    if kind == "average":  # E6: soft vote, so its top-3 % level comes from its own training scores
        from sklearn.ensemble import VotingClassifier
        return lambda: VotingClassifier([("logistic", logistic()), ("trees", trees())], voting="soft")
    return {"logistic": logistic, "trees": trees}[kind]


KINDS = ("logistic", "trees", "average")


LOG_SETS = {"E10a log-vol": ["range_24h", "rv_1h", "rv_24h", "rv_7d", "rv_30d"],
            "E10b log-vol+dvol": ["range_24h", "rv_1h", "rv_24h", "rv_7d", "rv_30d", "dvol"],
            "E10c log-range+dvol": ["range_24h", "dvol"]}


def monotonic(n: int):
    def make():
        m = boom._model("trees")
        m.set_params(min_samples_leaf=500, monotonic_cst=[1] * n)
        return m
    return make


def log_columns(d: pd.DataFrame) -> pd.DataFrame:
    for c in LOG_SETS["E10b log-vol+dvol"]:
        d[f"log_{c}"] = np.log(d[c].where(d[c] > 0))
    return d


def compact() -> None:
    d = log_columns(load())
    for horizon in HORIZONS:
        y = d[f"_y{horizon}"].to_numpy(float)
        plans = [(f"{name} logistic", [f"log_{c}" for c in cs], maker("logistic")) for name, cs in LOG_SETS.items()]
        cols = [f"log_{c}" for c in LOG_SETS["E10b log-vol+dvol"]]
        plans.append(("E10d monotonic trees", cols, monotonic(len(cols))))
        for name, cols, make in plans:
            compare(name, d, y, {yr: scores(d, y, cols, make, *year(yr), horizon) for yr in YEARS}, horizon, "big")


def why() -> None:
    """Take the two winners apart (development years only)."""
    d = load()
    y = d["_sy4"].to_numpy(float)
    base = columns(("base",))
    parts = {"why: no hour/weekend": [c for c in base if c not in ("hour", "weekend")],
             "why: only hour/weekend": ["hour", "weekend"],
             "why: hour + vol ratio": ["hour", "weekend", "rv_ratio_1d_30d"] if "rv_ratio_1d_30d" in d else ["hour", "weekend", "vol_ratio"]}
    for name, cols in parts.items():
        compare(name, d, y, {yr: scores(d, y, cols, maker("trees"), *year(yr), 4) for yr in YEARS}, 4, "surprise")

    way = d["_way4"].to_numpy(float)
    cols = columns(SETS["E3 +positioning"])
    for yr in YEARS:
        train, mine = masks(d._time, *year(yr), 4)
        train, mine = train & (way != 0), mine & (way != 0)
        up = way == 1
        model = maker("logistic")().fit(d.loc[train, cols], up[train])
        p = model.predict_proba(d.loc[mine, cols])[:, 1]
        sure = np.abs(p - 0.5) >= np.quantile(np.abs(model.predict_proba(d.loc[train, cols])[:, 1] - 0.5), 0.7)
        rules = way_rules(d)
        best = max(rules, key=lambda k: (rules[k][train] == up[train]).mean())
        weights = pd.Series(model[-1].coef_[0], index=cols)
        print(f"way 4h {yr}: on the {int(sure.sum())} 'sure' booms model {((p > 0.5) == up[mine])[sure].mean():.1%}, "
              f"rule '{best}' on the same rows {(rules[best][mine] == up[mine])[sure].mean():.1%}")
        print("  strongest weights (+ = up):", {k: round(float(v), 2) for k, v in weights.reindex(weights.abs().sort_values(ascending=False).index)[:6].items()})


def final() -> None:
    """PLAN.md "Freeze": the two chosen models on 2025-2026, once."""
    global YEARS, LOG
    opened = HERE / "holdout_log.jsonl"
    if opened.exists():
        raise SystemExit("2025-26 was already opened; see holdout_log.jsonl")
    with open(opened, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"opened_at": pd.Timestamp.now(tz="UTC").isoformat(), "period": "2025-01..2026-11",
                             "look": "second"}) + "\n")
    YEARS, LOG = (2025, 2026), HERE / "data" / "final.jsonl"
    d = pd.read_pickle(TABLE).reset_index(drop=True)
    y = d["_sy4"].to_numpy(float)
    compare("W base trees", d, y, {yr: scores(d, y, columns(("base",)), maker("trees"), *year(yr), 4) for yr in YEARS},
            4, "surprise")
    way_compare(d, d["_way4"].to_numpy(float), columns(SETS["E3 +positioning"]), "logistic", 4, "D +positioning logistic")


def load() -> pd.DataFrame:
    d = pd.read_pickle(TABLE)
    return d[d._time < DEV_END].reset_index(drop=True)  # 2025-26 is not even loaded here


def run(target: str = "big", sets: dict = SETS, retrain: str | None = None) -> None:
    d = load()
    for horizon in HORIZONS:
        y = d[f"_{'y' if target == 'big' else 'sy'}{horizon}"].to_numpy(float)
        for name, groups in sets.items():
            for kind in KINDS:
                per_year = {yr: scores(d, y, columns(groups), maker(kind), *year(yr), horizon, retrain) for yr in YEARS}
                tag = f"{name} {kind}" + (" quarterly" if retrain else "")
                compare(tag, d, y, per_year, horizon, target)


def way_rules(d: pd.DataFrame) -> dict[str, np.ndarray]:
    """Direction with no model: momentum or reversal. True = up."""
    out = {}
    for c in ("ret_1h", "ret_4h", "ret_24h"):
        out[f"momentum {c}"] = d[c].to_numpy(float) > 0
        out[f"reversal {c}"] = d[c].to_numpy(float) < 0
    return out


def way_compare(d, way, cols, kind, horizon, name) -> dict:
    hit, sure, rule_hit, days, years = [], [], [], [], {}
    for yr in YEARS:
        train, mine = masks(d._time, *year(yr), horizon)
        train, mine = train & (way != 0), mine & (way != 0)
        up = way == 1
        model = maker(kind)().fit(d.loc[train, cols], up[train])
        p = model.predict_proba(d.loc[mine, cols])[:, 1]
        level = np.quantile(np.abs(model.predict_proba(d.loc[train, cols])[:, 1] - 0.5), 0.7)
        rules = way_rules(d)
        rules["majority"] = np.full(len(d), up[train].mean() > 0.5)
        best = max(rules.values(), key=lambda r: (r[train] == up[train]).mean())
        h, r = (p > 0.5) == up[mine], best[mine] == up[mine]
        hit.append(h), rule_hit.append(r), sure.append(np.abs(p - 0.5) >= level)
        days.append(d._time[mine].dt.floor("D").to_numpy())
        years[str(yr)] = {"n": int(mine.sum()), "accuracy": float(h.mean()), "rule": float(r.mean()),
                          "sure_n": int(sure[-1].sum()), "sure_accuracy": float(h[sure[-1]].mean()) if sure[-1].any() else None}
    hit, sure, rule_hit, days = map(np.concatenate, (hit, sure, rule_hit, days))
    low, high = boom._interval(hit.astype(float), days)
    slow, shigh = boom._interval(hit[sure].astype(float), days[sure])
    out = {"name": name, "target": "way", "horizon": horizon, "years": years, "accuracy": float(hit.mean()),
           "ci": [low, high], "rule": float(rule_hit.mean()), "sure_accuracy": float(hit[sure].mean()), "sure_ci": [slow, shigh],
           "better": bool(all(v["accuracy"] > v["rule"] for v in years.values()) and low > max(0.5, rule_hit.mean()))}
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(out) + "\n")
    print(f"way {horizon:2}h {name:26} " + " ".join(f"{k}: {v['accuracy']:.1%} (rule {v['rule']:.1%}, n={v['n']})" for k, v in years.items())
          + f" | pooled {out['accuracy']:.1%} [{low:.1%},{high:.1%}] vs rule {out['rule']:.1%}"
          + f" | sure30% {out['sure_accuracy']:.1%} [{slow:.1%},{shigh:.1%}] {'BETTER' if out['better'] else ''}", flush=True)
    return out


def direction() -> None:
    d = load()
    for horizon in HORIZONS:
        way = d[f"_way{horizon}"].to_numpy(float)
        for name in ("E0 base", "E1 +har", "E2 +flow", "E3 +positioning", "all"):
            for kind in KINDS:
                way_compare(d, way, columns(SETS[name]), kind, horizon, f"{name} {kind}")


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "data":
        build()
    elif what == "run":
        run()
    elif what == "compact":
        compact()
    elif what == "why":
        why()
    elif what == "final":
        final()
    elif what == "target":
        run("surprise", sets={k: SETS[k] for k in ("E0 base", "all")})
    elif what == "way":
        direction()
    elif what == "quarterly":
        run(sets={k: SETS[k] for k in ("E0 base", "all")}, retrain="QS")
