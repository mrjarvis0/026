"""Replay T01's own signal and risk code over past bars (rules: PREREGISTRATION.md).
    python research/t01_study/replay.py <1-minute BTC csv>
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "agents" / "T01_Smart_Binance_Intelligence"))
from backend import config  # noqa: E402
from backend.analysis import indicators, risk, signals  # noqa: E402
from backend.trading import fees  # noqa: E402

THRESHOLDS = (1.0, 1.5, 2.0, 2.1, 2.5, 3.0)
FEE, SLIP, START = 0.001, 0.0005, 1000.0


def simulate(o, h, l, c, atr, score, *, threshold, warmup=250, end=None, fee=FEE, slip=0.0, gate=True,
             start=START, allow=None, force_exit=None) -> dict:
    """Bar by bar. A decision on bar k's close is filled at bar k+1's open. Returns {"trades", "final"}."""
    end = len(c) if end is None else end
    cash, pos, trades = start, None, []
    pending = None                                    # "buy" | "sell" decided on the previous close

    def close(k, price, reason):
        nonlocal cash, pos
        exit_price = price * (1 - slip)
        pnl, pct = fees.round_trip_pnl(pos["entry"], exit_price, pos["qty"], fee)
        cash += fees.exit_proceeds(pos["qty"], exit_price, fee)
        trades.append({"pnl": pnl, "pct": pct, "reason": reason, "entry": pos["entry"], "exit": exit_price,
                       "qty": pos["qty"], "bars": k - pos["bar"], "fee": pos["fee"] + pos["qty"] * exit_price * fee})
        pos = None

    for k in range(warmup, end):
        if pending == "buy" and pos is None:
            price, a = o[k] * (1 + slip), atr[k - 1]
            qty = risk.position_size(cash, price, "paper", 0, a, 0.0) if a > 0 else 0.0
            cost = fees.entry_cost(qty, price, fee)
            if qty > 0 and cost <= cash:
                cash -= cost
                pos = {"entry": price, "qty": qty, "bar": k, "fee": qty * price * fee,
                       "stop": risk.stop_loss_price(price, "buy", a, 0.0), "tp": risk.take_profit_price(price, "buy", a)}
        elif pending in ("sell", "trend_off") and pos is not None:
            close(k, o[k], "signal_sell" if pending == "sell" else "trend_off")
        pending = None
        if pos is not None:                           # a stop is checked first; a gap fills at the open
            if l[k] <= pos["stop"]:
                close(k, min(pos["stop"], o[k]), "stop_loss")
            elif h[k] >= pos["tp"]:
                close(k, max(pos["tp"], o[k]) if o[k] >= pos["tp"] else pos["tp"], "take_profit")
            else:
                new = risk.maybe_trail_stop(pos["stop"], h[k], pos["entry"])
                pos["stop"] = new if new is not None else pos["stop"]
        if pos is not None and force_exit is not None and force_exit[k]:
            pending = "trend_off"
        elif pos is not None and score[k] <= -threshold:
            pending = "sell"
        elif (pos is None and score[k] >= threshold and atr[k] > 0 and (allow is None or allow[k])
              and (not gate or risk.target_worth_it(c[k], atr[k]))):
            pending = "buy"
    if pos is not None:
        close(end - 1, c[end - 1], "end_of_data")
    return {"trades": trades, "final": cash}


def prepare(csv: str, minutes: int):
    """OHLC arrays plus T01's vote score and ATR on each closed bar (all of it uses only past bars)."""
    d = pd.read_csv(csv)
    d.columns = [x.lower() for x in d.columns]
    g = d.groupby(d.index // minutes)
    bars = pd.DataFrame({"date": g["date"].last(), "open": g["open"].first(), "high": g["high"].max(),
                         "low": g["low"].min(), "close": g["close"].last(), "volume": g["volume"].sum()})
    bars = bars.iloc[:-1] if len(d) % minutes else bars
    frame = indicators.compute_all(
        [[i * 1000, r.open, r.high, r.low, r.close, r.volume] for i, r in enumerate(bars.itertuples())])
    score = np.zeros(len(frame))
    for k in range(29, len(frame)):
        score[k] = signals.generate_signal(frame.iloc[k - 29:k + 1]).details["net_score"]
    return (bars["open"].to_numpy(), bars["high"].to_numpy(), bars["low"].to_numpy(), bars["close"].to_numpy(),
            np.nan_to_num(frame["atr"].to_numpy()), score, bars["date"].to_numpy())


def summarize(res: dict, start=START) -> dict:
    t = res["trades"]
    pct = np.array([x["pct"] for x in t])
    if not len(t):
        return {"n": 0, "final": res["final"]}
    rng = np.random.default_rng(0)
    means = [rng.choice(pct, len(pct)).mean() for _ in range(2000)]
    return {"n": len(t), "win": 100 * np.mean(pct > 0), "exp_pct": pct.mean(), "exp_usd": np.mean([x["pnl"] for x in t]),
            "gross_pct": np.mean([(x["exit"] / x["entry"] - 1) * 100 for x in t]), "total": res["final"] - start,
            "fees": sum(x["fee"] for x in t), "ci": (np.percentile(means, 2.5), np.percentile(means, 97.5)),
            "final": res["final"], "days": np.mean([x["bars"] for x in t])}


def study(csv: str, minutes: int) -> dict:
    o, h, l, c, atr, score, date = prepare(csv, minutes)
    split = int(0.6 * len(c))
    out = {"bars": len(c), "split": str(date[split])[:10], "hold": {}, "rows": {}}
    for name, (a, b) in {"train": (250, split), "holdout": (split, len(c))}.items():
        out["hold"][name] = round(START * c[b - 1] / o[a], 1)
        for th in THRESHOLDS:
            for variant, kw in {"app": {}, "slip": {"slip": SLIP}, "nogate": {"gate": False}}.items():
                out["rows"][(name, th, variant)] = summarize(simulate(o, h, l, c, atr, score, threshold=th, warmup=a,
                                                                      end=b, **kw))
    eligible = {th: out["rows"][("train", th, "app")]["exp_pct"] for th in THRESHOLDS
                if out["rows"][("train", th, "app")]["n"] >= 100}
    out["best"] = max(eligible, key=eligible.get) if eligible else None
    return out


def show(minutes: int, r: dict) -> None:
    print(f"\n=== {minutes}-minute bars: {r['bars']} bars, split at {r['split']} | do nothing 1000 | buy and hold: "
          f"train {r['hold']['train']}, holdout {r['hold']['holdout']}")
    for variant in ("app", "slip", "nogate"):
        print(f"-- {variant}")
        print("   thr | TRAIN trades  per-trade%  total$ | HOLDOUT trades  win%  gross%  per-trade%   total$  95% range")
        for th in THRESHOLDS:
            a, b = r["rows"][("train", th, variant)], r["rows"][("holdout", th, variant)]
            if not b["n"] or not a["n"]:
                print(f"   {th:>3} |  (too few trades)"); continue
            print(f"   {th:>3} | {a['n']:>11} {a['exp_pct']:>10.3f} {a['total']:>8.1f} | {b['n']:>14} {b['win']:>5.1f} "
                  f"{b['gross_pct']:>7.3f} {b['exp_pct']:>11.3f} {b['total']:>8.1f}  [{b['ci'][0]:.3f}, {b['ci'][1]:.3f}]")
    best = r["best"]
    if best is None:
        print("PRE-REGISTERED RULE: no threshold had 100 train trades."); return
    b = r["rows"][("holdout", best, "app")]
    works = b["n"] > 0 and b["exp_pct"] > 0 and b["total"] > 0 and b["ci"][0] > 0
    print(f"PRE-REGISTERED RULE: best on train = {best}; holdout per-trade {b['exp_pct']:.3f}% total {b['total']:.1f}$ "
          f"interval [{b['ci'][0]:.3f}, {b['ci'][1]:.3f}] -> {'WORKS' if works else 'DOES NOT WORK'}")


if __name__ == "__main__":
    for m in (15, 60):
        show(m, study(sys.argv[1], m))
