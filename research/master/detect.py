"""The pooled five-coin early-warning test (PREREGISTRATION.md).

    python detect.py valid    choose logistic or trees on 2024
    python detect.py test     judge 2025-01..2026-11 once (logged)
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "btc"), str(HERE.parent / "eth"), str(HERE.parent / "boom"), str(HERE)]
import boom  # noqa: E402
import detector  # noqa: E402  (targets, filled logistic)
import signals  # noqa: E402
import watch  # noqa: E402  (market_features: market group only)

import study  # noqa: E402
from fetch import COINS  # noqa: E402

VALID_FROM = pd.Timestamp("2024-01-01", tz="UTC")
TEST_FROM = pd.Timestamp("2025-01-01", tz="UTC")
SHARE = 0.03


def inputs(coin: str):
    if coin == "BTC":
        return signals.hourly_candles(), signals.metrics(), signals.funding()
    s = f"{coin}USDT"
    return (signals.hourly_candles(s, study.RAW), signals.metrics(s, study.RAW),
            signals.funding(s, study.RAW, f"funding_{coin}_2026-11.json"))


def thresholds() -> dict[str, float]:
    """3 % scaled by how much wider the coin's days are than BTC's, on 2021-12..2023-12 only."""
    ranges = {}
    for coin in COINS:
        d = study.load(coin, "1d")
        d = d[d.index < VALID_FROM]
        ranges[coin] = float(((d.high - d.low) / d.close).median())
    return {c: round(max(3.0, 3.0 * ranges[c] / ranges["BTC"]), 2) for c in COINS}


def dataset(horizon: int, limits: dict) -> pd.DataFrame:
    btc = watch.market_features(*inputs("BTC"))
    btc = btc[["ret_1h", "ret_4h", "range_1h_x"]].add_prefix("btc_")
    parts = []
    for coin in COINS:
        candles, m, fund = inputs(coin)
        x = watch.market_features(candles, m, fund)
        x = x.join(btc)
        x = x[(x.index >= study.START) & (x.index < study.END)]
        ev = study.read(coin, "events")
        ev = ev[ev.move_pct.abs() >= limits[coin]].sort_values("start_utc")
        y, way = detector.targets(x.index, ev.start_utc, np.where(ev.direction == "PUMP", 1, -1), horizon)
        ratio = candles.close.reindex(x.index)
        calm = (x.range_1h_x < 1) & (x.volume_x < 1) & (ratio.pct_change().abs().reindex(x.index) < 0.005)
        x = x.astype("float32")
        x["_y"], x["_way"], x["_calm"], x["_coin"] = y, way, calm.to_numpy(), coin
        x["_time"] = x.index
        parts.append(x.reset_index(drop=True))
    return pd.concat(parts, ignore_index=True)


def fit(kind: str, x: pd.DataFrame, y: np.ndarray):
    if kind == "logistic":
        return detector._filled_logistic(x).fit(x, y)
    m = boom._model("trees")
    m.set_params(min_samples_leaf=500)
    return m.fit(x, y)


def score_part(d: pd.DataFrame, score: np.ndarray, cut: float, mask: np.ndarray, horizon: int) -> dict:
    sub = d[mask]
    fire = boom.decluster(score[mask] >= cut, sub._coin.to_numpy(), horizon)
    y = sub._y.to_numpy(float)
    days = sub._time.dt.floor("D").to_numpy()
    low, high = boom._interval(y[fire], days[fire])
    n = int(fire.sum())
    return {"alerts": n, "precision": float(y[fire].mean()) if n else None, "ci": [low, high],
            "base": float(y.mean()), "booms_hours": int(y.sum())}


def verdict(r: dict) -> str:
    if r["alerts"] < 30:
        return "not enough evidence"
    return "pass" if r["ci"][0] >= 2 * r["base"] else "fail"


def run(part: str) -> None:
    limits = thresholds()
    print("big move thresholds %:", limits, flush=True)
    result: dict = {"thresholds": limits}
    for horizon in (4, 24):
        d = dataset(horizon, limits)
        cols = [c for c in d.columns if not c.startswith("_")]
        gap = pd.Timedelta(hours=horizon)
        cut_from = VALID_FROM if part == "valid" else TEST_FROM
        train = (d._time < cut_from - gap).to_numpy()
        judge = ((d._time >= VALID_FROM) & (d._time < TEST_FROM) if part == "valid" else (d._time >= TEST_FROM)).to_numpy()
        kinds = ("logistic", "trees")
        if part == "test":
            chosen = json.loads((HERE / "data" / "out" / "valid.json").read_text())[f"{horizon}h"]["chosen"]
            kinds = (chosen,)
        block: dict = {}
        for kind in kinds:
            model = fit(kind, d.loc[train, cols], d._y[train])
            score = model.predict_proba(d[cols])[:, 1]
            cut = float(np.quantile(score[train], 1 - SHARE))
            rows = {}
            for coin in (*COINS, "ALL"):
                mine = judge if coin == "ALL" else judge & (d._coin == coin).to_numpy()
                r = {"model": score_part(d, score, cut, mine, horizon),
                     "calm": score_part(d, score, cut, mine & d._calm.to_numpy(bool), horizon)}
                simple = d.range_24h.to_numpy()
                r["simple_rule"] = score_part(d, simple, float(np.nanquantile(simple[train], 1 - SHARE)), mine, horizon)
                rows[coin] = r
            booms = train & (d._way != 0).to_numpy()
            way = fit(kind, d.loc[booms, cols], (d._way[booms] == 1).astype(int))
            for coin in (*COINS, "ALL"):
                mine = judge & (d._way != 0).to_numpy()
                if coin != "ALL":
                    mine = mine & (d._coin == coin).to_numpy()
                right = (way.predict(d.loc[mine, cols]) == (d._way[mine] == 1)).astype(float)
                low, high = boom._interval(np.asarray(right), d._time[mine].dt.floor("D").to_numpy())
                rows[coin]["direction"] = {"accuracy": float(np.mean(right)), "ci": [low, high], "n": int(mine.sum())}
                rows[coin]["verdict"] = {"warning": verdict(rows[coin]["model"]), "calm": verdict(rows[coin]["calm"]),
                                         "direction": "pass" if low > 0.5 else "fail"}
            block[kind] = rows
            for coin, r in rows.items():
                m, c, s, w = r["model"], r["calm"], r["simple_rule"], r["direction"]
                fmt = lambda v: "-" if v is None else f"{v:.1%}"
                print(f"{horizon:2}h {kind:8} {coin:4} alerts={m['alerts']:4} right={fmt(m['precision'])} base={m['base']:.1%} low={m['ci'][0]:.1%} "
                      f"| calm {c['alerts']:3} {fmt(c['precision'])} | simple {fmt(s['precision'])} | way {w['accuracy']:.1%} "
                      f"| {r['verdict']['warning']}/{r['verdict']['calm']}/{r['verdict']['direction']}", flush=True)
        if part == "valid":
            mean = {k: np.mean([block[k][c]["model"]["precision"] or 0 for c in COINS]) for k in kinds}
            block["chosen"] = max(mean, key=mean.get)
            print(f"{horizon}h chosen: {block['chosen']}", flush=True)
        result[f"{horizon}h"] = block
        del d
    if part == "test":
        with open(HERE / "holdout_log.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"opened_at": datetime.now(timezone.utc).isoformat(), "period": "2025-01..2026-11"}) + "\n")
    (HERE / "data" / "out" / f"{part}.json").write_text(json.dumps(result, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    run(sys.argv[1])
