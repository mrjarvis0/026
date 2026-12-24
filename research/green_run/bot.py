"""Paper bot for the green-run pullback. It reads public candles and writes a diary; it sends no order and needs no key.
The signals and the trade rules are runup.py's own, so what it does is what was tested.

    python research/green_run/bot.py scan     the limit orders that would be waiting right now, across the top 200
    python research/green_run/bot.py run      keep going: after every 15m candle, update data/trades.csv
    python research/green_run/bot.py status   the diary so far

Arms: "his" = the rules as the operator gave them (15m), "tuned" = the settings the study chose on train data.
"""
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import runup as g  # noqa: E402
from agents.A005_Market_Data_Intelligence.core.lock import acquire_lock  # noqa: E402

OUT = HERE / "data"  # git-ignored by the repo's "data/" rule
TF_MS = {tf: k * g.MIN15 for tf, k in g.TFS.items()}
FIELDS = ["arm", "coin", "tf", "kind", "signal_utc", "entry", "stop", "target", "status", "r", "price"]


def arms():
    out = {f"his {kind}": (g.HIS, i) for i, kind in enumerate(g.KINDS)}
    results = HERE / "results.json"
    if results.exists():
        chosen = json.loads(results.read_text(encoding="utf-8"))["chosen"]
        out.update({f"tuned {kind}": (tuple(chosen[kind]), i) for i, kind in enumerate(g.KINDS)})
    return out


def latest(symbol, tf):
    """The last 500 closed candles: enough for any run, its wait and its hold."""
    now = time.time() * 1000
    rows = [r[:5] for r in g.get("klines", symbol=symbol, interval=tf, limit=501) if r[6] < now]
    return g.Series(np.array(rows, float).reshape(-1, 5))


def orders(symbol, series, book, start):
    """Every paper order of this coin from signals known at or after `start` (ms), with where it stands now."""
    out = []
    for arm, (setting, kind) in book.items():
        tf, n, r, pick, wait, stop, target, least = setting
        name = list(g.TFS)[tf]
        p = series[name]
        if len(p.c) < 30:
            continue
        for t, _, peak, zones in g.signals(p, g.GREENS[n], g.REDS[r]):
            known = int(p.ts[t]) + TF_MS[name]
            mine = [z for z in zones if z[0] == kind]
            if known < start or not mine:
                continue
            for _, top, bottom in [max(mine, key=lambda z: z[1])] if pick else mine:
                stop_at = bottom - g.STOPS[stop] * p.atr[t]
                risk = top - stop_at
                if risk / top < g.MIN_RISK[least]:
                    continue
                goal = peak if g.TARGETS[target] is None else top + g.TARGETS[target] * risk
                f, net, fee = g.play(p.h, p.l, p.c, t, top, bottom, p.atr[t], peak)
                result = net[wait, stop, target, least]
                if f is None or f - t > g.WAITS[wait]:
                    status = "expired" if len(p.c) - t - 1 >= g.WAITS[wait] else "waiting"
                elif not np.isfinite(result):
                    status = "open"
                else:
                    gross = result + fee[wait, stop, target, least]
                    status = "loss" if gross <= -0.999 else "win" if abs(gross - (goal - top) / risk) < 1e-6 else "time exit"
                out.append({"arm": arm, "coin": symbol, "tf": name, "kind": g.KINDS[kind],
                            "signal_utc": datetime.fromtimestamp(known / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M"),
                            "entry": f"{top:.8g}", "stop": f"{stop_at:.8g}", "target": f"{goal:.8g}", "status": status,
                            "r": "" if not np.isfinite(result) else f"{result:.3f}", "price": f"{p.c[-1]:.8g}"})
    return out


def sweep(coins, book, start):
    """All orders of all coins; a coin that cannot be read is skipped this round and named."""
    needed = {list(g.TFS)[setting[0]] for setting, _ in book.values()}

    def one(symbol):
        try:
            return orders(symbol, {tf: latest(symbol, tf) for tf in needed}, book, start), None
        except (OSError, ValueError) as e:
            return [], f"{symbol}: {e}"

    with ThreadPoolExecutor(max_workers=4) as pool:
        done = list(pool.map(one, coins))
    bad = [why for _, why in done if why]
    if bad:
        print(f"{len(bad)} coins not read this round, e.g. {bad[0]}", flush=True)
    return [row for rows, _ in done for row in rows]


def key(row):
    return row["arm"], row["coin"], row["signal_utc"], row["entry"]


def diary():
    path = OUT / "trades.csv"
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as fh:
        return {key(row): row for row in csv.DictReader(fh)}


def save(rows):
    with open(OUT / "trades.tmp", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, FIELDS)
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda row: (row["signal_utc"], row["coin"], row["arm"])))
    (OUT / "trades.tmp").replace(OUT / "trades.csv")


def summary(rows):
    for arm in sorted({row["arm"] for row in rows}):
        mine = [row for row in rows if row["arm"] == arm]
        done = [float(row["r"]) for row in mine if row["r"]]
        count = {st: sum(row["status"] == st for row in mine) for st in ("waiting", "open", "expired")}
        print(f"{arm:<10} closed {len(done):>4}  winners {sum(x > 0 for x in done):>4}  total {sum(done):+8.2f} R after fee  "
              f"open {count['open']}  waiting {count['waiting']}  expired {count['expired']}", flush=True)


def scan():
    coins, _ = g.top_coins()
    book = arms()
    longest = max(g.WAITS[s[4]] * TF_MS[list(g.TFS)[s[0]]] for s, _ in book.values())
    rows = [r for r in sweep(coins, book, int(time.time() * 1000) - longest) if r["status"] == "waiting"]
    rows.sort(key=lambda r: float(r["price"]) / float(r["entry"]))  # nearest to filling first
    print(f"{len(rows)} waiting paper orders (nearest first; no order is sent)")
    for r in rows[:40]:
        away = 100 * (float(r["price"]) / float(r["entry"]) - 1)
        print(f"  {r['coin']:<14} {r['arm']:<10} {r['tf']:<3} BUY {r['entry']:>12}  stop {r['stop']:>12}  target {r['target']:>12}  price {away:.2f}% above")


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    lock = acquire_lock(OUT / "bot.lock")
    if lock is None:
        print("already running (lock held)")
        return
    state = OUT / "state.json"
    if not state.exists():
        coins, _ = g.top_coins()
        state.write_text(json.dumps({"start_ms": int(time.time() * 1000), "coins": coins}), encoding="utf-8")
    saved = json.loads(state.read_text(encoding="utf-8"))
    print("paper bot: forward trades only, since", datetime.fromtimestamp(saved["start_ms"] / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M"),
          "UTC. Ctrl+C to stop.", flush=True)
    while True:
        try:
            rows = diary()
            rows.update({key(r): r for r in sweep(saved["coins"], arms(), saved["start_ms"])})
            save(rows)
            summary(list(rows.values()))
        except OSError as e:
            print("retrying:", e, flush=True)
        time.sleep(900 - time.time() % 900 + 10)  # just after the next 15m close


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")  # some coin names are not in the console's alphabet
    command = sys.argv[1] if len(sys.argv) > 1 else "status"
    if command == "scan":
        scan()
    elif command == "run":
        try:
            run()
        except KeyboardInterrupt:
            print("stopped")
    else:
        rows = list(diary().values())
        summary(rows) if rows else print("no paper trades yet")
