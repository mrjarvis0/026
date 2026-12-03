"""Can a boom be called a few minutes ahead, and can one that has just started be caught? Rules in
PLAN.md ("Boom ke kuch minute pehle / shuru hote hi"), written before this ran.

    python onset.py run      A (minutes-ahead warning with timer) and B (just-started trigger), once
Offline research: nothing here alerts or trades.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import lab as _paths  # noqa: E402,F401  (puts the research folders on sys.path)
import boom  # noqa: E402
import events  # noqa: E402
import final  # noqa: E402  (mean_interval)
import study  # noqa: E402
import unseen  # noqa: E402

OLD = ("BTC", "ETH", "BNB", "XRP", "SOL")
CONFIGS = {"15m>=0.4%": (15, 0.004, (1, 3, 5, 10, 15)), "60m>=0.8%": (60, 0.008, (5, 15, 30, 60)),
           "60m>=2%": (60, 0.02, (5, 15, 30, 60))}
K, SHARE, COST, FLOORS = 3.0, 0.02, 0.003, (0.01, 0.02)
TEST_FROM = pd.Timestamp("2025-01-01", tz="UTC")
PER_COIN_TRAIN = 120_000


def first_hit(ref: np.ndarray, high: np.ndarray, low: np.ndarray, barrier: np.ndarray, horizon: int,
              rows: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """For each row: how many rows later price first reached ref*(1 +/- barrier), and which side
    (+1 / -1; 0 with a step = both in one bar). Step 0: not reached, or not enough future to say."""
    rows = np.arange(len(ref)) if rows is None else rows
    step, side = np.zeros(len(rows), int), np.zeros(len(rows), int)
    for n, i in enumerate(rows):
        up = high[i + 1:i + 1 + horizon] >= ref[i] * (1 + barrier[i])
        down = low[i + 1:i + 1 + horizon] <= ref[i] * (1 - barrier[i])
        hit = up | down
        if hit.any():
            k = int(hit.argmax())
            step[n], side[n] = k + 1, int(up[k]) - int(down[k])
    return step, side


def triggers(df: pd.DataFrame, floor: float) -> pd.DataFrame:
    """Rows where the last 5 minutes moved at least `floor` and 3 x normal: i = row, way = +1 / -1."""
    move = df.Close / df.Close.shift(5) - 1
    sigma = np.log(df.Close).diff().rolling(boom.LONG).std().shift(5)  # normal = before this move
    fire = (move.abs() >= np.maximum(floor, K * sigma * np.sqrt(5))).to_numpy()
    i = np.flatnonzero(fire)
    keep, until = [], -1
    for k in i:
        if k >= until:
            keep.append(k)
            until = k + 60
    keep = np.array(keep, int)
    return pd.DataFrame({"i": keep, "way": np.sign(move.to_numpy()[keep]).astype(int)})


def outcomes(df: pd.DataFrame, t: pd.DataFrame, floor: float) -> pd.DataFrame:
    """Enter at the next minute's open. `first`: +1 went on by `floor` before turning back by it."""
    opn, high, low, close = (df[c].to_numpy(float) for c in ("Open", "High", "Low", "Close"))
    rows = []
    for i, way in zip(t.i, t.way):
        if i + 61 > len(df) or np.isnan(close[i + 1:i + 61]).any():
            continue  # the hour after is not fully there
        entry = opn[i + 1]
        up, down = high[i + 1:i + 61] >= entry * (1 + floor), low[i + 1:i + 61] <= entry * (1 - floor)
        hit = up | down
        k = int(hit.argmax())
        side = int(up[k]) - int(down[k]) if hit.any() else 0
        rows.append({"i": i, "time": df.index[i], "way": way, "entry": entry, "first": side * way,
                     "minutes": k + 1 if hit.any() else 0,
                     "net_15": way * (close[i + 15] / entry - 1) - COST, "net_60": way * (close[i + 60] / entry - 1) - COST})
    return pd.DataFrame(rows)


def candles(coin: str) -> pd.DataFrame:
    study.RAW = ORIGINAL_RAW if coin in OLD else unseen.RAW
    d = events.load(f"{coin}USDT", "1m", root=study.root(coin))
    d = d[(d.index >= study.START) & (d.index < study.END)]
    d = d.rename(columns={"open": "Open", "high": "High", "low": "Low", "close": "Close", "volume": "Volume"})
    return d[["Open", "High", "Low", "Close", "Volume"]].asfreq("1min")


ORIGINAL_RAW = study.RAW


def train(btc: pd.DataFrame) -> dict:
    rng = np.random.default_rng(0)
    xs, ys = [], {name: [] for name in CONFIGS}
    for coin in OLD:
        df = candles(coin)
        x = boom.features(df, btc).astype("float32")
        labels = {n: boom.labels(df, h, K, floor).to_numpy() for n, (h, floor, _) in CONFIGS.items()}
        ok = x.notna().all(axis=1).to_numpy() & (df.index < TEST_FROM - pd.Timedelta("61min"))
        for y in labels.values():
            ok &= ~np.isnan(y)
        pick = np.sort(rng.choice(np.flatnonzero(ok), PER_COIN_TRAIN, replace=False))
        xs.append(x.iloc[pick])
        for n in CONFIGS:
            ys[n].append(labels[n][pick])
        print("train sample", coin, flush=True)
        del df, x, labels
    x = pd.concat(xs, ignore_index=True)
    models = {}
    for name in CONFIGS:
        y = np.concatenate(ys[name])
        mag = boom._model("trees").fit(x, (y != 0).astype(float))
        cut = float(np.quantile(mag.predict_proba(x)[:, 1], 1 - SHARE))
        way = boom._model("logistic").fit(x[y != 0], (y[y != 0] == 1).astype(int))
        models[name] = (mag, cut, way)
        print(f"fitted {name}: usual rate in training {float((y != 0).mean()):.2%}", flush=True)
    return models


def warn(coin: str, df: pd.DataFrame, x: pd.DataFrame, models: dict) -> tuple[list[pd.DataFrame], dict]:
    close, high, low = (df[c].to_numpy(float) for c in ("Close", "High", "Low"))
    sigma = np.log(df.Close).diff().rolling(boom.LONG).std().to_numpy()
    test = (df.index >= TEST_FROM) & x.notna().all(axis=1).to_numpy()
    out, usual = [], {}
    for name, (horizon, floor, _) in CONFIGS.items():
        mag, cut, way = models[name]
        y = boom.labels(df, horizon, K, floor).to_numpy()
        rows = np.flatnonzero(test & ~np.isnan(y))
        usual[name] = [float((y[rows] != 0).sum()), len(rows)]
        score = mag.predict_proba(x.iloc[rows])[:, 1]
        fire = rows[boom.decluster(score >= cut, np.full(len(rows), coin), horizon)]
        fire = fire[fire + 1 + horizon < len(df)]
        j = fire + 1  # one minute late, as registered
        fire, j = fire[~np.isnan(y[j]) & ~np.isnan(close[j + horizon])], j[~np.isnan(y[j]) & ~np.isnan(close[j + horizon])]
        side = np.where(way.predict_proba(x.iloc[fire])[:, 1] > 0.5, 1, -1) if len(fire) else np.array([], int)
        barrier = np.maximum(K * sigma * np.sqrt(horizon), floor)
        step, _ = first_hit(close, high, low, barrier, horizon, j)
        out.append(pd.DataFrame({"config": name, "coin": coin, "time": df.index[fire], "label": y[j], "side": side,
                                 "minutes": step, "net": side * (close[j + horizon] / close[j] - 1) - COST}))
    return out, usual


def judge_warning(alerts: pd.DataFrame, usual: dict, name: str) -> dict:
    a = alerts[alerts.config == name]
    horizon, _, marks = CONFIGS[name]
    days = a.time.dt.floor("D").to_numpy()
    hit = (a.label != 0).to_numpy()
    low, high = boom._interval(hit.astype(float), days)
    right = (a.label[hit] == a.side[hit]).to_numpy()
    way_low, way_high = boom._interval(right.astype(float), days[hit])
    money_low, money_high = final.mean_interval(a.net.to_numpy(), days)
    base = usual[name][0] / usual[name][1]
    came = a.minutes[hit & (a.minutes > 0)]
    return {"alerts": int(len(a)), "per_coin_per_day": float(len(a) / (a.coin.nunique() * max(a.time.dt.floor("D").nunique(), 1))),
            "usual": base, "boom_after": float(hit.mean()), "boom_after_ci": [low, high],
            "direction": float(right.mean()), "direction_ci": [way_low, way_high],
            "net": float(a.net.mean()), "net_ci": [money_low, money_high],
            "within_minutes": {str(m): float((hit & (a.minutes > 0) & (a.minutes <= m)).mean()) for m in marks},
            "median_minutes_to_boom": float(came.median()) if len(came) else None,
            "pass": {"warning": bool(low >= 2 * base), "direction": bool(way_low > 0.5), "money": bool(money_low > 0)}}


def judge_trigger(t: pd.DataFrame) -> dict:
    out = {}
    for label, part in (("2022-24", t[t.time < TEST_FROM]), ("2025-26", t[t.time >= TEST_FROM])):
        days = part.time.dt.floor("D").to_numpy()
        decided = (part["first"] != 0).to_numpy()
        on = (part["first"][decided] == 1).to_numpy()
        low, high = boom._interval(on.astype(float), days[decided])
        net_low, net_high = final.mean_interval(part.net_60.to_numpy(), days)
        out[label] = {"triggers": int(len(part)), "decided": float(decided.mean()), "went_on": float(on.mean()),
                      "went_on_ci": [low, high], "net_15": float(part.net_15.mean()), "net_60": float(part.net_60.mean()),
                      "net_60_ci": [net_low, net_high], "median_net_60": float(part.net_60.median()),
                      "median_minutes": float(part.minutes[decided].median())}
    out["pass"] = bool(all(v["went_on_ci"][0] > 0.5 and v["net_60_ci"][0] > 0 for v in out.values()))
    return out


def run() -> None:
    done = HERE / "data" / "onset.json"
    if done.exists():
        raise SystemExit("already run once; see data/onset.json")
    btc = candles("BTC")
    models = train(btc)
    alerts, usual, caught = [], {}, {floor: [] for floor in FLOORS}
    for coin in (*OLD, *unseen.NEW):
        df = candles(coin)
        x = boom.features(df, btc).astype("float32")
        found, rates = warn(coin, df, x, models)
        alerts += found
        for name, (hits, n) in rates.items():
            group = usual.setdefault("old" if coin in OLD else "new", {}).setdefault(name, [0.0, 0])
            group[0], group[1] = group[0] + hits, group[1] + n
        for floor in FLOORS:
            caught[floor].append(outcomes(df, triggers(df, floor), floor).assign(coin=coin))
        print("judged", coin, flush=True)
        del df, x
    alerts = pd.concat(alerts, ignore_index=True)
    alerts.to_csv(HERE / "data" / "onset_alerts.csv", index=False)
    result = {"warning": {}, "trigger": {}}
    for group, coins in (("old", OLD), ("new", unseen.NEW)):
        result["warning"][group] = {n: judge_warning(alerts[alerts.coin.isin(coins)], usual[group], n) for n in CONFIGS}
    for floor in FLOORS:
        t = pd.concat(caught[floor], ignore_index=True)
        t.to_csv(HERE / "data" / f"onset_trigger_{int(floor * 100)}pct.csv", index=False)
        result["trigger"][f"{floor:.0%}"] = judge_trigger(t)
    done.write_text(json.dumps(result, indent=1), encoding="utf-8")
    report(result)


def report(r: dict) -> None:
    for group, configs in r["warning"].items():
        for name, v in configs.items():
            timer = " ".join(f"{m}m:{s:.1%}" for m, s in v["within_minutes"].items())
            print(f"WARN {group} {name:10} alerts {v['alerts']} ({v['per_coin_per_day']:.1f}/coin/day) boom after {v['boom_after']:.1%} "
                  f"[low {v['boom_after_ci'][0]:.1%}] usual {v['usual']:.1%} | timer {timer} median {v['median_minutes_to_boom']} min "
                  f"| direction {v['direction']:.1%} [low {v['direction_ci'][0]:.1%}] | net {v['net']:+.2%} "
                  f"[{v['net_ci'][0]:+.2%},{v['net_ci'][1]:+.2%}] | {v['pass']}")
    for floor, v in r["trigger"].items():
        for period in ("2022-24", "2025-26"):
            p = v[period]
            print(f"TRIGGER {floor} {period}: n {p['triggers']} decided {p['decided']:.0%} went on {p['went_on']:.1%} "
                  f"[{p['went_on_ci'][0]:.1%},{p['went_on_ci'][1]:.1%}] net15 {p['net_15']:+.2%} net60 {p['net_60']:+.2%} "
                  f"[{p['net_60_ci'][0]:+.2%},{p['net_60_ci'][1]:+.2%}] median net60 {p['median_net_60']:+.2%}")
        print(f"TRIGGER {floor} pass: {v['pass']}")


if __name__ == "__main__":
    if sys.argv[1:] == ["run"]:
        run()
    else:
        report(json.loads((HERE / "data" / "onset.json").read_text(encoding="utf-8")))
