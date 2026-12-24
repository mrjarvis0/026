"""Forward paper test of FVG and CCZ on HOMEUSDT, with a daily re-choice of settings. Rules: PREREGISTRATION.md.
Paper only: reads public candles, sends no order, needs no key.

    python research/forward/paper.py run       keep going: each closed 15m candle updates the paper trades
    python research/forward/paper.py status    what is open, what closed, today's settings, the order book now
    python research/forward/paper.py check <folder with COIN-USDT_15m.csv.gz> COIN...
                                               replay the daily choice on past and random prices (check.md)
"""
import csv
import ctypes
import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "ccz"), str(HERE.parent / "fvg"), str(HERE.parents[1])]
import pullback as p  # noqa: E402  (CCZ's pattern, hold and cost; brings A009's structure marks)
import study  # noqa: E402
from agents.A005_Market_Data_Intelligence.core.lock import acquire_lock  # noqa: E402

s, HOLD, COST = p.s, p.HOLD, p.COST
SYMBOL, API = "HOMEUSDT", "https://fapi.binance.com/fapi/v1/klines"
OUT, BOOK = HERE / "data", HERE.parent / "improve" / "data" / "flow"
CANDLE, DAY = pd.Timedelta(minutes=15), pd.Timedelta(days=1)
WINDOW, MIN_TRADES = pd.Timedelta(days=90), 30
STRATEGIES = {"FVG": (1.0, 2.0, 3.0), "CCZ": (None, 1.0, 2.0)}  # targets in R; None = the old peak
FIXED = {"FVG": "15m trend=0 wait=50 stop=0.1 target=2", "CCZ": "15m trend=1 wait=50 stop=0.1 target=peak"}


def play(h, l, c, k, d, top, bottom, a, wait, stop, target, away):
    """A zone known at candle `k`: a limit order at its near edge. `stop` in ATR beyond the far edge, `target` in R
    (None = the old peak), `away` = ATR price must first move off the zone (0 = none)."""
    end = k + wait + HOLD + 2
    hi, lo, cl, top, bottom = s._frame(h[k:end], l[k:end], c[k:end], d, top, bottom)
    stop_at, goal, peak = bottom - stop * a, top + away * a, hi[0]
    risk = top - stop_at
    out = {"entry": float(d * top), "stop": float(d * stop_at), "target": None, "fill": None, "exit": None, "r": None, "status": "waiting"}
    for t in range(1, min(wait + 1, len(hi))):
        if peak >= goal:
            if lo[t] <= top:
                tp = peak if target is None else top + target * risk
                out.update(fill=k + t, target=float(d * tp))
                if lo[t] <= stop_at:
                    return {**out, "status": "loss", "exit": k + t, "r": -1.0}
                lost = s._first(lo[t + 1:t + HOLD + 1] <= stop_at)
                won = s._first(hi[t + 1:t + HOLD + 1] >= tp)
                if lost is not None and (won is None or lost <= won):
                    return {**out, "status": "loss", "exit": k + t + 1 + lost, "r": -1.0}
                if won is not None:
                    return {**out, "status": "win", "exit": k + t + 1 + won, "r": float((tp - top) / risk)}
                if len(cl) > t + HOLD:
                    return {**out, "status": "time", "exit": k + t + HOLD, "r": float((cl[t + HOLD] - top) / risk)}
                return {**out, "status": "open"}
        elif lo[t] <= stop_at:
            return {**out, "status": "broke"}
        peak = max(peak, hi[t])
    if len(hi) > wait:
        out["status"] = "expired"
    elif peak >= goal:  # resting order; the target shown is where it would be now
        out["target"] = float(d * (peak if target is None else top + target * risk))
    return out


def hourly(d):
    g = d.set_index("ts").resample("1h")
    out = g.agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
    return out[g.size() == 4].reset_index()


def all_trades(d):
    """Every zone of both strategies under every setting of the grid, one row each."""
    rows = []
    for tf, x, step in (("15m", d, CANDLE), ("1h", hourly(d), 4 * CANDLE)):
        o, h, l, c = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
        ts, a, trend = x.ts.to_numpy(), s.atr(h, l, c), s.trend(h, l)
        zones = {"FVG": ([(g["i"], g["dir"], g["top"], g["bottom"]) for g in s.fvgs(h, l, c)], 0.0),
                 "CCZ": ([(z["k"], z["dir"], z["top"], z["bottom"]) for z in p.patterns(o, h, l, c)], p.PEAK)}
        for name, (found, away) in zones.items():
            found = [z for z in found if np.isfinite(a[z[0]])]
            for wait in (50, 200):
                for stop in (0.1, 0.5):
                    for target in STRATEGIES[name]:
                        label = "peak" if target is None else int(target)
                        for k, way, top, bottom in found:
                            r = play(h, l, c, k, way, top, bottom, a[k], wait, stop, target, away)
                            risk = abs(r["entry"] - r["stop"])
                            net = None if r["r"] is None else r["r"] - COST * abs(r["entry"]) / risk
                            row = (way, ts[k] + step, None if r["fill"] is None else ts[r["fill"]],
                                   None if r["exit"] is None else ts[r["exit"]] + step, r["entry"], r["stop"], r["target"], r["status"], r["r"], net)
                            for with_trend in (0, 1) if trend[k] == way else (0,):
                                rows.append((name, f"{tf} trend={with_trend} wait={wait} stop={stop} target={label}", *row))
    t = pd.DataFrame(rows, columns=["strategy", "cfg", "dir", "known", "filled", "exited", "entry", "stop", "target", "status", "r", "net"])
    for col in ("known", "filled", "exited"):
        t[col] = pd.to_datetime(t[col])
    t[["target", "r", "net"]] = t[["target", "r", "net"]].astype(float)
    return t


def choose(trades, day):
    """The setting with the best mean R after cost among trades closed in the 90 days before `day`."""
    w = trades[trades.exited.le(day) & trades.exited.gt(day - WINDOW)]
    g = w.groupby("cfg").net.agg(["mean", "count"])
    g = g[g["count"] >= MIN_TRADES]
    if g.empty:
        return None
    best = g["mean"].idxmax()
    return str(best), round(float(g["mean"][best]), 4), int(g["count"][best])


def forward(d, start):
    """Paper trades of the signals known after `start`, for the fixed setting and for each day's choice."""
    t = all_trades(d)
    last = d.ts.iloc[-1] + CANDLE
    out, choices = [], []
    for name in STRATEGIES:
        mine = t[t.strategy == name]
        live = mine[mine.known > start]
        out.append(live[live.cfg == FIXED[name]].assign(arm="fixed"))
        for day in pd.date_range(start.normalize(), last.normalize(), freq="D"):
            pick = choose(mine, day)
            if pick is None:
                continue
            choices.append({"day": str(day.date()), "strategy": name, "cfg": pick[0], "window_r": pick[1], "window_n": pick[2]})
            out.append(live[(live.cfg == pick[0]) & (live.known > day) & (live.known <= day + DAY)].assign(arm="tuned"))
    return pd.concat(out).sort_values(["known", "strategy", "arm"]).reset_index(drop=True), choices


def score(t, rng):
    """Closed trades: count, win %, mean R after cost and its 95 % interval from resampling whole days."""
    t = t.dropna(subset=["net"])
    if t.empty:
        return {"n": 0, "won": None, "net": None, "lo": None, "hi": None}
    g = t.groupby(t.known.dt.date).net.agg(["sum", "count"]).to_numpy(float)
    boot = g[rng.integers(0, len(g), (1000, len(g)))].sum(1)
    lo, hi = np.percentile(boot[:, 0] / boot[:, 1], [2.5, 97.5])
    return {"n": len(t), "won": round(100 * float((t.status == "win").mean()), 1), "net": round(float(t.net.mean()), 3),
            "lo": round(float(lo), 3), "hi": round(float(hi), 3)}


def replay(d, rng):
    """What the daily choice would have done over past candles, from the first day that has a full window."""
    t, _ = forward(d, d.ts.iloc[0] + WINDOW)
    return {name: {arm: score(t[(t.strategy == name) & (t.arm == arm)], rng) for arm in ("fixed", "tuned")} for name in STRATEGIES}


def check(folder, coins):
    rng = np.random.default_rng(study.SEED)
    series = {c: study.load(Path(folder), c, "15m")[["ts", "Open", "High", "Low", "Close", "Volume"]] for c in coins}
    for c, d in series.items():
        series[c] = d.assign(ts=d.ts.dt.tz_localize(None))
    for seed in (1, 2, 3):
        move = np.random.default_rng(seed).normal(0, 1, (3, 40000))
        close = np.exp(np.cumsum(move[0] * 0.004))
        opened = np.r_[close[0], close[:-1]]
        series[f"random {seed}"] = pd.DataFrame({
            "ts": pd.date_range("2025-01-01", periods=len(close), freq="15min"), "Open": opened, "Close": close, "Volume": 1.0,
            "High": np.maximum(opened, close) * np.exp(np.abs(move[1]) * 0.002),
            "Low": np.minimum(opened, close) * np.exp(-np.abs(move[2]) * 0.002)})
    lines = ["# The daily choice replayed on past prices", "", "R = the amount risked. R after cost; 95 % interval from resampling days.", "",
             "| prices | strategy | setting | trades | target hit % | R after cost per trade | 95 % |", "|---|---|---|---|---|---|---|"]
    for label, d in series.items():
        for name, arms in replay(d, rng).items():
            for arm, r in arms.items():
                lines.append(f"| {label} | {name} | {arm} | {r['n']} | {r['won']} | {r['net']} | {r['lo']} to {r['hi']} |")
        print(label, "done", flush=True)
    (HERE / "check.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[4:]))


def fetch(since):
    """Closed 15m candles from `since` (UTC). Public endpoint, no key."""
    start, rows = int(since.tz_localize("UTC").timestamp() * 1000), []
    while True:
        with urllib.request.urlopen(f"{API}?symbol={SYMBOL}&interval=15m&startTime={start}&limit=1500", timeout=30) as resp:
            batch = json.load(resp)
        rows += batch
        if len(batch) < 1500:
            break
        start = batch[-1][0] + 1
    rows = [r for r in rows if r[6] < time.time() * 1000]
    return pd.DataFrame({"ts": pd.to_datetime([r[0] for r in rows], unit="ms"),
                         **{k: [float(r[i]) for r in rows] for i, k in enumerate(("Open", "High", "Low", "Close", "Volume"), 1)}})


def update(d, start, out=OUT):
    """Rewrite the trades from the candles; a day's choice is also appended to choices.jsonl the first time it is made."""
    trades, choices = forward(d, start)
    trades.to_csv(out / "trades.tmp", index=False)
    (out / "trades.tmp").replace(out / "trades.csv")
    log = out / "choices.jsonl"
    seen = {(x["day"], x["strategy"]): x["cfg"] for x in map(json.loads, log.read_text(encoding="utf-8").splitlines())} if log.exists() else {}
    with open(log, "a", encoding="utf-8") as fh:
        for x in choices:
            old = seen.get((x["day"], x["strategy"]))
            if old is None:
                fh.write(json.dumps(x) + "\n")
                print("setting for", x["day"], x["strategy"], x["cfg"], "| last 90 days:", x["window_r"], "R over", x["window_n"], flush=True)
            elif old != x["cfg"]:
                print("WARNING: recomputed setting differs from the logged one:", x["day"], x["strategy"], old, "->", x["cfg"], flush=True)
    counts = trades.status.value_counts().to_dict()
    print(f"{d.ts.iloc[-1] + CANDLE} UTC  {SYMBOL} {d.Close.iloc[-1]}  paper trades {counts}", flush=True)


def running(out=OUT):
    lock = acquire_lock(out / "paper.lock")
    if lock is None:
        return True
    lock.close()
    return False


def run(out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    lock = acquire_lock(out / "paper.lock")
    if lock is None:
        print("already running (lock held)")
        return
    if sys.platform == "win32":  # an all-night run: no idle sleep while this process lives (a closed lid still sleeps)
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    state = out / "state.json"
    if not state.exists():
        state.write_text(json.dumps({"start": str(pd.Timestamp.now("UTC").tz_localize(None).floor("s"))}), encoding="utf-8")
    start = pd.Timestamp(json.loads(state.read_text(encoding="utf-8"))["start"])
    print("forward paper test since", start, "UTC - Ctrl+C to stop", flush=True)
    d, shown = None, None
    while True:
        try:
            new = fetch(start - WINDOW - 10 * DAY if d is None else d.ts.iloc[-1] + CANDLE)
            if len(new):
                d = new if d is None else pd.concat([d, new], ignore_index=True)
            if d is not None and d.ts.iloc[-1] != shown:
                update(d, start, out)
                shown = d.ts.iloc[-1]
        except (OSError, ValueError) as e:  # network or a bad reply: try again, the candles are fetched from where we are
            print("retrying:", e, flush=True)
        time.sleep(30)


def status(out=OUT):
    state = out / "state.json"
    if not state.exists():
        print("not started yet")
        return
    print("runner:", "running" if running(out) else "STOPPED", "| forward since", json.loads(state.read_text(encoding="utf-8"))["start"], "UTC")
    book = sorted(BOOK.glob("????-??-??.csv"))
    if book:
        with open(book[-1], newline="", encoding="utf-8") as fh:
            rows = [r for r in csv.DictReader(fh) if r["coin"] == SYMBOL[:-4]]
        if rows:
            r = rows[-1]
            print(f"order book {r['minute']} UTC: price {r['close']}, buy side within 1% ${float(r['bid_usd_1'] or 0):,.0f}, "
                  f"sell side ${float(r['ask_usd_1'] or 0):,.0f}, spread {float(r['spread_bps'] or 0):.1f} bps")
    log = out / "choices.jsonl"
    if log.exists():
        latest = {x["strategy"]: x for x in map(json.loads, log.read_text(encoding="utf-8").splitlines())}
        for x in latest.values():
            print(f"setting {x['day']} {x['strategy']}: {x['cfg']} (last 90 days {x['window_r']} R over {x['window_n']})")
    if not (out / "trades.csv").exists():
        return
    t = pd.read_csv(out / "trades.csv", parse_dates=["known", "filled", "exited"])
    print("\nstrategy arm    closed  target-hit  total R after cost  open  waiting")
    for name in STRATEGIES:
        for arm in ("fixed", "tuned"):
            x = t[(t.strategy == name) & (t.arm == arm)]
            done = x.dropna(subset=["net"])
            print(f"{name:<8} {arm:<6} {len(done):>6} {int((done.status == 'win').sum()):>11} {done.net.sum():>19.2f}"
                  f" {int((x.status == 'open').sum()):>5} {int((x.status == 'waiting').sum()):>8}")
    live = t[t.status.isin(["open", "waiting"])].tail(8)
    if len(live):
        print("\nnewest orders (UTC):")
        for r in live.itertuples():
            print(f"  {r.known:%m-%d %H:%M} {r.strategy} {r.arm:<5} {'BUY ' if r.dir == 1 else 'SELL'} at {r.entry:.6g} stop {r.stop:.6g} {r.status}")


if __name__ == "__main__":
    command, rest = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("status", [])
    if command == "run":
        try:
            run()
        except KeyboardInterrupt:
            print("stopped")
    elif command == "check":
        check(rest[0], rest[1:])
    else:
        status()
