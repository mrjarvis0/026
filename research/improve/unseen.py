"""Five coins no model here has ever seen: the clean test (PLAN.md "Unseen coins").

    python unseen.py get klines     download (checksum verified) into data/unseen/raw
    python unseen.py get futures
    python unseen.py build          booms (checked against raw candles) and the hourly table
    python unseen.py test           judge the four frozen candidates, ONCE
Models learn only from the five old coins; the new ones are only judged.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import lab  # noqa: E402  (sets the research paths)
import boom  # noqa: E402
import detect  # noqa: E402
import detector  # noqa: E402
import fetch  # noqa: E402
import study  # noqa: E402
import tune  # noqa: E402

NEW = ("ADA", "LINK", "AVAX", "LTC", "DOT")  # in none of the earlier studies
BASE = HERE / "data" / "unseen"
RAW, OUT, TABLE = BASE / "raw", BASE / "out", BASE / "table.pkl"
OPENED = HERE / "holdout_log.jsonl"
H = 4


def get(part: str) -> None:
    fetch.FETCH, fetch.base.RAW = NEW, RAW
    fetch.run({"klines": fetch.klines, "futures": fetch.futures}[part](), part)


def build() -> None:
    study.RAW, study.OUT = RAW, OUT
    checks = {}
    for coin in NEW:
        study.find(coin)
        table, joined = study.read(coin, "booms"), study.read(coin, "events")
        checks[coin] = {"booms": len(table), "boom_mismatches": study.check_rows(coin, table),
                        "events": len(joined), "event_mismatches": study.check_rows(coin, joined),
                        "missed": {tf: study.completeness(coin, table, tf)["not_near_any_listed_boom"]
                                   for tf in ("1d", "4h", "1h", "15m")}}
        print(coin, checks[coin], flush=True)
    (OUT / "checks.json").write_text(json.dumps(checks, indent=1), encoding="utf-8")
    detect.COINS = ("BTC", *NEW)  # thresholds: same formula, same early period, against BTC
    lab.COINS, lab.TABLE = NEW, TABLE
    print("thresholds %:", detect.thresholds(), flush=True)
    lab.build()


def rows(d: pd.DataFrame, y: np.ndarray, start: pd.Timestamp, end: pd.Timestamp) -> tuple[np.ndarray, np.ndarray]:
    """Learn from old coins before `start`; judge new coins inside [start, end)."""
    train, inside = lab.masks(d._time, start, end, H)
    new = d._new.to_numpy(bool)
    known = ~np.isnan(y)
    return train & ~new & known, inside & new & known


def passes(years: dict, low: float, rule: float) -> bool:
    """`years`: year -> (model, rule). Above the rule every year, and the pooled low end above 50 % and the rule."""
    return all(m > r for m, r in years.values()) and low > max(0.5, rule)


def warning(d: pd.DataFrame, make, cols: list[str], years: tuple[int, ...]) -> dict:
    from sklearn.metrics import average_precision_score
    y = d["_sy4"].to_numpy(float)
    folds, simple, per_coin = [], [], []
    for yr in years:
        train, mine = rows(d, y, *lab.year(yr))
        model = make().fit(d.loc[train, cols], y[train])
        cut = np.full(len(d), np.quantile(model.predict_proba(d.loc[train, cols])[:, 1], 1 - lab.SHARE))
        score = np.full(len(d), np.nan)
        score[mine] = model.predict_proba(d.loc[mine, cols])[:, 1]
        column = lambda c, sign: sign * np.nan_to_num(d[c].to_numpy(float), nan=1.0)
        rule = max((column(*r) for r in lab.SIMPLE), key=lambda s: average_precision_score(y[train], s[train]))
        folds.append(lab.judge(d, y, score, cut, mine, H))
        simple.append(lab.judge(d, y, rule, np.full(len(d), np.quantile(rule[train], 1 - lab.SHARE)), mine, H))
        for coin in NEW:
            one = mine & (d._coin == coin).to_numpy()
            r = lab.judge(d, y, score, cut, one, H)
            per_coin.append((coin, yr, r["precision"], r["alerts"], r["base"]))
    pool = lambda rs: {**{k: np.concatenate([r[k] for r in rs]) for k in ("_fire", "_y", "_days")},
                       "precision": float(sum(r["precision"] * r["alerts"] for r in rs) / max(sum(r["alerts"] for r in rs), 1))}
    a, b = pool(simple), pool(folds)
    gain = detector.paired_gain(a, b)
    low, high = boom._interval(b["_y"][b["_fire"]], b["_days"][b["_fire"]])
    return {"years": {str(yr): {"precision": r["precision"], "simple": s["precision"], "ap": r["ap"], "simple_ap": s["ap"],
                                "alerts": r["alerts"], "base": r["base"]} for yr, r, s in zip(years, folds, simple)},
            "precision": b["precision"], "precision_ci": [low, high], "simple_precision": a["precision"],
            "base": float(b["_y"].mean()), "alerts": int(b["_fire"].sum()), "gain": gain["gain"], "gain_ci": gain["ci"],
            "pass": bool(gain["ci"][0] > 0 and all(r["ap"] > s["ap"] for r, s in zip(folds, simple))),
            "per_coin": per_coin}


def direction(d: pd.DataFrame, make, cols: list[str], years: tuple[int, ...]) -> dict:
    way = d["_way4"].to_numpy(float)
    up = way == 1
    known = np.where(way != 0, 1.0, np.nan)  # direction exists only where a big move came
    kept = {k: [] for k in ("hit", "rule", "sure", "days", "coin")}
    by_year, sure_year = {}, {}
    for yr in years:
        train, mine = rows(d, known, *lab.year(yr))
        model = make().fit(d.loc[train, cols], up[train])
        level = np.quantile(np.abs(model.predict_proba(d.loc[train, cols])[:, 1] - 0.5), 0.7)
        p = model.predict_proba(d.loc[mine, cols])[:, 1]
        rules = lab.way_rules(d)
        rules["majority"] = np.full(len(d), up[train].mean() > 0.5)  # as in PLAN.md E9
        best = max(rules.values(), key=lambda r: (r[train] == up[train]).mean())
        hit, rule, sure = (p > 0.5) == up[mine], best[mine] == up[mine], np.abs(p - 0.5) >= level
        for k, v in zip(kept, (hit, rule, sure, d._time[mine].dt.floor("D").to_numpy(), d._coin[mine].to_numpy())):
            kept[k].append(v)
        by_year[str(yr)] = (float(hit.mean()), float(rule.mean()))
        sure_year[str(yr)] = (float(hit[sure].mean()), float(rule[sure].mean()))
    hit, rule, sure, days, coin = (np.concatenate(v) for v in kept.values())
    low, high = boom._interval(hit.astype(float), days)
    slow, shigh = boom._interval(hit[sure].astype(float), days[sure])
    return {"n": int(len(hit)), "accuracy": float(hit.mean()), "ci": [low, high], "rule": float(rule.mean()),
            "years": by_year, "pass": bool(passes(by_year, low, float(rule.mean()))),
            "sure_n": int(sure.sum()), "sure_accuracy": float(hit[sure].mean()), "sure_ci": [slow, shigh],
            "sure_rule": float(rule[sure].mean()), "sure_years": sure_year,
            "sure_pass": bool(passes(sure_year, slow, float(rule[sure].mean()))),
            "per_coin": {c: [float(hit[coin == c].mean()), float(rule[coin == c].mean()), int((coin == c).sum()),
                             float(hit[(coin == c) & sure].mean()), int(((coin == c) & sure).sum())] for c in NEW}}


def candidates() -> dict:
    w2, d2 = tune.best("w"), tune.best("d")
    return {"W": (warning, lab.maker("trees"), lab.columns(("base",))),
            "W2": (warning, tune.w_maker(w2["depth"], w2["leaf"], w2["lr"], w2["iters"]), lab.columns(tune.W_SETS[w2["set"]])),
            "D": (direction, lab.maker("logistic"), lab.columns(lab.SETS["E3 +positioning"])),
            "D2": (direction, tune.d_maker(d2["C"]), lab.columns(tune.D_SETS[d2["set"]]))}


def test() -> None:
    if any('"coins"' in line for line in OPENED.read_text(encoding="utf-8").splitlines()):
        raise SystemExit("the unseen coins were already opened; see holdout_log.jsonl")
    todo = candidates()  # fails here, before opening, if tuning is not finished
    old, new = pd.read_pickle(lab.TABLE), pd.read_pickle(TABLE)
    d = pd.concat([old.assign(_new=False), new.assign(_new=True)], ignore_index=True)
    with open(OPENED, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"opened_at": pd.Timestamp.now(tz="UTC").isoformat(), "coins": list(NEW),
                             "period": "2025-01..2026-11 (2023-24 as secondary)"}) + "\n")
    out = {}
    for name, (judge, make, cols) in todo.items():
        out[name] = {"main": judge(d, make, cols, (2025, 2026)), "secondary": judge(d, make, cols, (2023, 2024))}
        (BASE / "result.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
        for part, r in out[name].items():
            if name.startswith("W"):
                print(f"{name:3} {part:9} right {r['precision']:.1%} [{r['precision_ci'][0]:.1%},{r['precision_ci'][1]:.1%}] "
                      f"rule {r['simple_precision']:.1%} any hour {r['base']:.1%} alerts {r['alerts']} "
                      f"gain {r['gain']:+.1%} [{r['gain_ci'][0]:+.1%},{r['gain_ci'][1]:+.1%}] {'PASS' if r['pass'] else 'FAIL'}", flush=True)
            else:
                print(f"{name:3} {part:9} n {r['n']} model {r['accuracy']:.1%} [{r['ci'][0]:.1%},{r['ci'][1]:.1%}] rule {r['rule']:.1%} "
                      f"{'PASS' if r['pass'] else 'FAIL'} | sure n {r['sure_n']} {r['sure_accuracy']:.1%} "
                      f"[{r['sure_ci'][0]:.1%},{r['sure_ci'][1]:.1%}] rule {r['sure_rule']:.1%} {'PASS' if r['sure_pass'] else 'FAIL'}", flush=True)


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "get":
        get(sys.argv[2])
    else:
        {"build": build, "test": test}[command]()
