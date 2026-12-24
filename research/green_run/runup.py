"""The operator's green-run pullback: buy the dip into a fair value gap or into the 1-2 red candles of a run of 8+ green
candles. Rules fixed before the first run: PREREGISTRATION.md. Public candles only, no key, no order.

    python research/green_run/runup.py fetch          top-200 Binance spot coins, 2 years of 15m candles (~250 MB)
    python research/green_run/runup.py study          choose a setting on train, judge it on unseen coins and months
    python research/green_run/runup.py study random   the same on random prices; it must not pass
"""
import gzip
import http.client
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from agents.A009_Technical_Pattern_Intelligence import structure as s  # noqa: E402

DATA = ROOT / "data" / "research" / "green_run"
API = "https://data-api.binance.vision/api/v3/"  # Binance's public market-data host
NOT_COINS = set(("USDC FDUSD TUSD USDP DAI BUSD EUR AEUR EURI USD1 USDE XUSD USDS BFUSD RLUSD U RWUSD PAXG XAUT WBTC WBETH BNSOL "
                 # tokenized stocks and funds (by name: the exchange list does not mark them)
                 "ANTB AVGOB BABAB BMNRB BNCB COINB CRCLB CRWVB DRAMB EWYB GOOGLB INTCB IRENB KORUB LITEB MINIMAXB MRVLB MSTRB MUB "
                 "MUUB NBISB NVDAB QQQB SKDDB SKHYB SNDKB SNXXB SOXLB SOXSB SPCXB TQQQB TSLAB TSMB "
                 "AMDB AXTIB HOODB METAB MRNAB QNTB").split())  # ponytail: a name list; new listings need adding
MIN15, DAY, WEEK = 900_000, 86_400_000, 7 * 86_400_000
SPAN = 730 * DAY
SPLIT = int(np.datetime64("2026-05-01", "ms").astype(np.int64))

TFS = {"15m": 1, "1h": 4, "4h": 16}
GREENS, REDS = (6, 8, 10), (2, 3)
KINDS, PICKS = ("FVG", "RED"), ("every zone", "nearest only")
WAITS, STOPS, TARGETS, MIN_RISK = (50, 200), (0.1, 0.5), (None, 1.0, 2.0, 3.0), (0.0, 0.01)
HOLD, COST, FAKES, MIN_TRADES, BOOT = 100, 0.002, 2, 200, 2000
HIS = (0, 1, 0, 0, 0, 0, 0, 0)  # tf, N, K, pick, wait, stop, target, min risk: 15m, 8, 2, every, 50, 0.1, run high, none


# ---------------------------------------------------------------- data

def get(path, **query):
    url = API + path + ("?" + urllib.parse.urlencode(query) if query else "")
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept-Encoding": "gzip"}), timeout=30) as r:
                if int(r.headers.get("x-mbx-used-weight-1m") or 0) > 3000:  # the limit is 6000; leave room for the fleet
                    time.sleep(5)
                body = r.read()
                return json.loads(gzip.decompress(body) if r.headers.get("content-encoding") == "gzip" else body)
        except urllib.error.HTTPError as e:
            if e.code not in (418, 429, 500, 502, 503):
                raise
            time.sleep(int(e.headers.get("Retry-After") or 10))
        except (OSError, ValueError, EOFError, http.client.HTTPException):
            time.sleep(2 ** attempt)
    raise OSError(f"gave up on {path}")


def top_coins(n=200):
    """(symbols by 24h quote volume, {symbol: smallest order in USDT})."""
    trading = {}
    for x in get("exchangeInfo")["symbols"]:
        if x["status"] == "TRADING" and x["quoteAsset"] == "USDT" and x["baseAsset"] not in NOT_COINS:
            least = [f.get("minNotional") for f in x["filters"] if f["filterType"] in ("NOTIONAL", "MIN_NOTIONAL")]
            trading[x["symbol"]] = float(least[0]) if least else 0.0
    ranked = sorted((t for t in get("ticker/24hr") if t["symbol"] in trading), key=lambda t: -float(t["quoteVolume"]))
    return [t["symbol"] for t in ranked[:n]], trading


def candles(symbol, since):
    """Closed 15m candles from `since` (ms) as rows of [open time ms, open, high, low, close]."""
    rows = []
    while True:
        batch = get("klines", symbol=symbol, interval="15m", startTime=since, limit=1000)
        rows += batch
        if len(batch) < 1000:
            break
        since = batch[-1][0] + 1
    now = time.time() * 1000
    return np.array([r[:5] for r in rows if r[6] < now], float).reshape(-1, 5)


def fetch():
    DATA.mkdir(parents=True, exist_ok=True)
    listed = DATA / "coins.json"
    if listed.exists():
        coins = json.loads(listed.read_text(encoding="utf-8"))["coins"]
    else:
        coins, least = top_coins()
        listed.write_text(json.dumps({"coins": coins, "min_order": {c: least[c] for c in coins}, "taken_ms": int(time.time() * 1000)}), encoding="utf-8")
    since = int(time.time() * 1000) - SPAN

    def one(symbol):
        path = DATA / f"{symbol}.npz"
        if not path.exists():
            x = candles(symbol, since)
            with open(path.with_suffix(".tmp"), "wb") as fh:
                np.savez_compressed(fh, x=x)
            path.with_suffix(".tmp").replace(path)

    with ThreadPoolExecutor(max_workers=12) as pool:
        for i, _ in enumerate(pool.map(one, coins), 1):
            if i % 20 == 0 or i == len(coins):
                print(i, "of", len(coins), "coins", flush=True)


def resample(x, k):
    """15m candles to k-candle ones; a bucket with a missing candle is dropped."""
    if k == 1 or not len(x):
        return x
    step = MIN15 * k
    key = x[:, 0].astype(np.int64) // step
    first = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    after = np.r_[first[1:], len(key)]
    out = np.c_[key[first] * step, x[first, 1], np.maximum.reduceat(x[:, 2], first), np.minimum.reduceat(x[:, 3], first), x[after - 1, 4]]
    return out[after - first == k]


# ---------------------------------------------------------------- the pattern

class Series:
    """One coin in one timeframe, with what every setting needs."""

    def __init__(self, x):
        self.ts = x[:, 0].astype(np.int64)
        self.o, self.h, self.l, self.c = x[:, 1], x[:, 2], x[:, 3], x[:, 4]
        self.green = self.c > self.o
        self.atr = s.atr(self.h, self.l, self.c)
        self.gaps = {g["i"]: g for g in s.fvgs(self.h, self.l, self.c) if g["dir"] == 1}


def setups(p, greens, reds):
    """(signal candle, first candle of the run): the `reds`-th red in a row after a run with `greens` green candles."""
    low, close, green = p.l.tolist(), p.c.tolist(), p.green.tolist()
    out, start, n, r = [], None, 0, 0
    for i in range(len(close)):
        if start is not None and close[i] < low[start]:
            start = None
        if green[i]:
            if start is None:
                start, n = i, 0
            n, r = n + 1, 0
        elif start is not None:
            r += 1
            if r == reds and n >= greens:
                out.append((i, start))
            if r == 3:
                start = None
    return out


def untouched(low, top):
    """Price moved wholly above the zone and never came back."""
    above = low > top
    return bool(above.any()) and bool(above[int(above.argmax()):].all())


def signals(p, greens, reds):
    """(signal candle, run start, run high, zones) for every signal. A zone is (kind, top, bottom) and appears once."""
    offered = set()
    for t, start in setups(p, greens, reds):
        if not np.isfinite(p.atr[t]):
            continue
        end = t - reds  # the last candle of the run before this pause
        found = [(0, i, i, p.gaps[i]["top"], p.gaps[i]["bottom"]) for i in range(start + 2, end + 1) if i in p.gaps]
        red = np.flatnonzero(~p.green[start:end + 1]) + start
        for block in np.split(red, np.flatnonzero(np.diff(red) != 1) + 1) if red.size else []:
            a, b = int(block[0]), int(block[-1])
            found.append((1, a, b, float(p.h[a:b + 1].max()), float(p.l[a:b + 1].min())))
        zones = []
        for kind, key, last, top, bottom in found:
            if (kind, key) not in offered and untouched(p.l[last + 1:t + 1], top):
                offered.add((kind, key))
                zones.append((kind, float(top), float(bottom)))
        yield t, start, float(p.h[start:t + 1].max()), zones


def raw(h, l, c, t, top, bottom, atr, peak):
    """A limit buy at `top` from candle t+1. Returns (candles until filled, 0 = never; R before cost for every
    stop x target, NaN = not finished; risk as a share of the entry for every stop)."""
    gross = [np.nan] * (len(STOPS) * len(TARGETS))
    risk = [(top - bottom + stop_atr * atr) / top for stop_atr in STOPS]
    hit = l[t + 1:t + 1 + max(WAITS)] <= top
    first = int(hit.argmax()) if hit.size else 0
    if not hit.size or not hit[first]:
        return 0, gross, risk
    f = t + 1 + first
    lows, highs = l[f + 1:f + 1 + HOLD], h[f + 1:f + 1 + HOLD]
    fell, rose, n = -np.minimum.accumulate(lows), np.maximum.accumulate(highs), len(lows)
    for i, stop_atr in enumerate(STOPS):
        stop = bottom - stop_atr * atr
        size = top - stop
        lost = 0 if l[f] <= stop else int(fell.searchsorted(-stop)) + 1  # candles after the fill; 0 = the fill candle
        for j, multiple in enumerate(TARGETS):
            goal = peak if multiple is None else top + multiple * size
            won = int(rose.searchsorted(goal)) + 1
            if lost <= n and lost <= won:
                gross[i * len(TARGETS) + j] = -1.0
            elif won <= n:
                gross[i * len(TARGETS) + j] = (goal - top) / size
            elif n == HOLD:
                gross[i * len(TARGETS) + j] = (c[f + HOLD] - top) / size
    return first + 1, gross, risk


def expand(off, gross, risk):
    """Many raw() results to R after cost and the cost in R, both [trade, wait, stop, target, min risk]; NaN = no trade."""
    off, risk = np.asarray(off), np.asarray(risk, float)
    gross = np.asarray(gross, float).reshape(len(off), len(STOPS), len(TARGETS))
    cost = COST / risk  # [trade, stop]
    after = (gross - cost[:, :, None])[:, None, :, :, None]
    filled = ((off[:, None] > 0) & (off[:, None] <= np.array(WAITS)))[:, :, None, None, None]
    wide = (risk[:, :, None] >= np.array(MIN_RISK))[:, None, :, None, :]
    net = np.where(filled & wide, after, np.nan)
    return net, np.where(np.isfinite(net), cost[:, None, :, None, None], 0.0)


def play(h, l, c, t, top, bottom, atr, peak):
    """One zone: (candle of the fill or None, R after cost [wait, stop, target, min risk], cost in R [same])."""
    off, gross, risk = raw(h, l, c, t, top, bottom, atr, peak)
    net, fee = expand([off], [gross], [risk])
    return (t + off if off else None), net[0], fee[0]


# ---------------------------------------------------------------- the study

class Totals:
    """Weekly sums, so nothing has to hold millions of trades in memory."""

    def __init__(self, weeks):
        shape = (2, 2, len(KINDS), len(TFS), len(GREENS), len(REDS), len(PICKS), weeks)  # group, real, kind, tf, N, K, pick, week
        self.r = np.zeros(shape + (len(WAITS), len(STOPS), len(TARGETS), len(MIN_RISK), 4), np.float32)  # sum R, trades, winners, sum fee
        self.came = np.zeros(shape + (len(WAITS), 2), np.float32)  # came back, offered
        self.signals = np.zeros((len(TFS), len(GREENS), len(REDS)))

    def put(self, cells, off, gross, risk, after):
        """Add many trades, summed per cell first. `after` = candles of data after each signal."""
        flat = np.ravel_multi_index(np.array(cells).T, self.r.shape[:8])
        order = np.argsort(flat, kind="stable")
        where, starts = np.unique(flat[order], return_index=True)
        off, after = np.asarray(off)[order], np.asarray(after)[order]
        net, fee = expand(off, np.asarray(gross, float)[order], np.asarray(risk, float)[order])
        got = np.isfinite(net)
        net = np.nan_to_num(net)
        block = np.stack([net, got, got & (net > 0), fee], axis=-1).astype(np.float32)
        back = (off[:, None] > 0) & (off[:, None] <= np.array(WAITS))
        came = np.stack([back, back | (after[:, None] >= np.array(WAITS))], axis=-1).astype(np.float32)
        for target, part in ((self.r, block), (self.came, came)):
            target.reshape((-1,) + target.shape[8:])[where] += np.add.reduceat(part, starts, axis=0)


def add(x, group, tot, rng, t0):
    """Every signal of one coin, its trades and the trades of its fake zones, into the totals."""
    weeks = tot.r.shape[7]
    for tf, (_, k) in enumerate(TFS.items()):
        y = resample(x, k)
        if len(y) < 300:
            continue
        p = Series(y)
        week = np.clip((p.ts - t0) // WEEK, 0, weeks - 1)
        cells, offs, grosses, risks, asked = [], [], [], [], []

        def record(cell, t, top, bottom, peak, nearest):
            off, gross, risk = raw(p.h, p.l, p.c, t, top, bottom, p.atr[t], peak)
            for pick in (0, 1) if nearest else (0,):
                cells.append(cell + (pick, week[t]))
                offs.append(off)
                grosses.append(gross)
                risks.append(risk)
                asked.append(len(p.c) - t - 1)

        for n, greens in enumerate(GREENS):
            for r, reds in enumerate(REDS):
                found = list(signals(p, greens, reds))
                tot.signals[tf, n, r] += len(found)
                placed = [[] for _ in KINDS]  # (signal, run high, distance and height in ATR, nearest) of every real zone
                for t, start, peak, zones in found:
                    for kind in range(len(KINDS)):
                        mine = [z for z in zones if z[0] == kind]
                        if not mine:
                            continue
                        best = max(mine, key=lambda z: z[1])
                        for zone in mine:
                            _, top, bottom = zone
                            record((group, 1, kind, tf, n, r), t, top, bottom, peak, zone is best)
                            placed[kind].append((t, peak, (p.c[t] - top) / p.atr[t], (top - bottom) / p.atr[t], zone is best))
                for kind, mine in enumerate(placed):
                    # Fakes: the same zone moved to another real zone's signal, so fakes are asked at the same moments
                    # (and volatility, hence fee) as the real ones.
                    for _ in range(FAKES):
                        for (t, _, dist, size, nearest), other in zip(mine, rng.permutation(len(mine))):
                            q, peak_q = mine[other][:2]
                            top_q = p.c[q] - dist * p.atr[q]
                            if q != t and top_q < p.l[q - reds + 1:q + 1].min() and top_q < peak_q:
                                record((group, 0, kind, tf, n, r), q, top_q, top_q - size * p.atr[q], peak_q, nearest)
        if cells:
            tot.put(cells, offs, grosses, risks, asked)


def mean_r(weekly, rng, other=None):
    """Mean R after cost of weekly rows [sum, trades, winners, fee] with a 95 % interval from resampling weeks;
    with `other`, also this minus that."""
    idx = rng.integers(0, len(weekly), (BOOT, len(weekly)))

    def one(w, before_fee=False):
        total = w.astype(float).sum(0)
        sums, counts = (w[:, 0] + (w[:, 3] if before_fee else 0)).astype(float)[idx].sum(1), w[:, 1].astype(float)[idx].sum(1)
        with np.errstate(invalid="ignore", divide="ignore"):
            boot = sums / counts
        return total, boot

    total, boot = one(weekly)
    if not total[1]:
        return None
    lo, hi = np.nanpercentile(boot, [2.5, 97.5])
    out = {"n": int(total[1]), "won": round(float(100 * total[2] / total[1]), 1), "net": round(float(total[0] / total[1]), 3),
           "lo": round(float(lo), 3), "hi": round(float(hi), 3), "fee": round(float(total[3] / total[1]), 3)}
    if other is not None:
        total2, boot2 = one(other)
        if total2[1]:
            lo, hi = np.nanpercentile(one(weekly, True)[1] - one(other, True)[1], [2.5, 97.5])
            gross, gross2 = (total[0] + total[3]) / total[1], (total2[0] + total2[3]) / total2[1]
            out.update(gross=round(float(gross), 3), fake=round(float(gross2), 3), diff=round(float(gross - gross2), 3),
                       diff_lo=round(float(lo), 3), diff_hi=round(float(hi), 3))
    return out


def judge(tot, group, kind, setting, weeks, rng):
    """One setting on the given weeks. kind None = both kinds together."""
    tf, n, r, pick, wait, stop, target, least = setting
    kinds = range(len(KINDS)) if kind is None else (kind,)
    groups = (0, 1) if group is None else (group,)

    def rows(real):
        return sum(tot.r[g, real, k, tf, n, r, pick, weeks, wait, stop, target, least] for g in groups for k in kinds)

    out = mean_r(rows(1), rng, rows(0))
    if out:
        for real, name in ((1, "came"), (0, "came_fake")):
            back, offered = sum(tot.came[g, real, k, tf, n, r, pick, weeks, wait] for g in groups for k in kinds).sum(0)
            out[name] = round(float(100 * back / offered), 1) if offered else None
    return out


def describe(setting):
    tf, n, r, pick, wait, stop, target, least = setting
    goal = "run high" if TARGETS[target] is None else f"{TARGETS[target]:g}R"
    return (f"{list(TFS)[tf]}, N={GREENS[n]}, K={REDS[r]}, {PICKS[pick]}, wait {WAITS[wait]}, stop {STOPS[stop]} ATR, target {goal}"
            + (", stop at least 1 %" if MIN_RISK[least] else ""))


def study(random=False):
    end = int(np.datetime64("2026-12-23", "ms").astype(np.int64))
    if random:
        coins = [f"R{i}" for i in range(60)]
        noise = np.random.default_rng(1)

        def load(_):  # a fair game: candles cut from a price path whose expected price never moves
            step = 0.0016
            path = np.exp(np.cumsum(noise.normal(-step * step / 2, step, 70_000 * 15))).reshape(-1, 15)
            opened = np.r_[1.0, path[:-1, -1]]
            ts = end - MIN15 * np.arange(70_000, 0, -1)
            return np.c_[ts, opened, np.maximum(path.max(1), opened), np.minimum(path.min(1), opened), path[:, -1]]
    else:
        listed = json.loads((DATA / "coins.json").read_text(encoding="utf-8"))
        coins, end = listed["coins"], listed["taken_ms"]

        def load(symbol):
            with np.load(DATA / f"{symbol}.npz") as z:
                return z["x"]

    t0 = end - SPAN
    weeks = int((end - t0) // WEEK) + 1
    split = int((SPLIT - t0) // WEEK)
    train, test, every = slice(0, split), slice(split + 1, weeks), slice(0, weeks)
    tot, rng, used = Totals(weeks), np.random.default_rng(26), 0
    for rank, symbol in enumerate(coins):
        x = load(symbol)
        if len(x) >= 1000:
            add(x, int(rank % 3 == 2), tot, rng, t0)
            used += 1
        if rank % 20 == 19:
            print(rank + 1, "of", len(coins), "coins", flush=True)

    res = {"coins": used, "weeks": weeks, "train_weeks": split, "his": {}, "tuned": {}, "grid": {}}
    for tf in (0, 1):
        setting = (tf,) + HIS[1:]
        for kind, name in ((0, "FVG"), (1, "RED"), (None, "both")):
            res["his"][f"{list(TFS)[tf]} {name}"] = {"all": judge(tot, None, kind, setting, every, rng), "unseen": judge(tot, 1, kind, setting, test, rng)}
    days = (weeks * 7)
    res["signals_a_day"] = {f"{tf} N=8 K=2": round(float(tot.signals[i, 1, 0]) / days, 1) for i, tf in enumerate(TFS)}

    chosen = []
    for kind, name in enumerate(KINDS):
        seen = tot.r[0, 1, kind][:, :, :, :, train].sum(4)  # [tf, N, K, pick, wait, stop, target, min risk, 4]
        judged = tot.r[1, 1, kind][:, :, :, :, test].sum(4)
        with np.errstate(invalid="ignore", divide="ignore"):
            score = np.where(seen[..., 1] >= MIN_TRADES, seen[..., 0] / seen[..., 1], -np.inf)
            later = np.where(judged[..., 1] >= MIN_TRADES, judged[..., 0] / judged[..., 1], np.nan)
        best = tuple(int(i) for i in np.unravel_index(int(score.argmax()), score.shape))
        chosen.append(best)
        ok = np.isfinite(score)
        res["grid"][name] = {"settings": int(ok.sum()), "positive_train": int((score[ok] > 0).sum()),
                             "positive_unseen": int(np.nansum(later[ok] > 0)), "positive_both": int(np.nansum((score > 0) & (later > 0)))}
        res["tuned"][name] = {"setting": describe(best), "train": judge(tot, 0, kind, best, train, rng), "unseen": judge(tot, 1, kind, best, test, rng)}

    def pooled(group, real, weeks_):
        return sum(tot.r[(group, real, kind) + b[:4] + (weeks_,) + b[4:]] for kind, b in enumerate(chosen))

    res["tuned"]["both"] = {"setting": "the two above, traded side by side", "train": mean_r(pooled(0, 1, train), rng, pooled(0, 0, train)),
                            "unseen": mean_r(pooled(1, 1, test), rng, pooled(1, 0, test))}
    res["chosen"] = {name: list(b) for name, b in zip(KINDS, chosen)}
    stem = "random" if random else "results"
    (HERE / f"{stem}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    (HERE / f"{stem}.md").write_text(markdown(res, random), encoding="utf-8")
    print(markdown(res, random))


def markdown(res, random=False):
    def row(label, r):
        if not r:
            return f"| {label} | 0 | | | | | |"
        came = f"{r.get('came')} ({r.get('came_fake')})" if "came" in r else ""
        fake = f"{r['gross']:+} ({r['fake']:+}): {r['diff']:+} [{r['diff_lo']:+}, {r['diff_hi']:+}]" if "diff" in r else ""
        return f"| {label} | {r['n']} | {r['won']} | **{r['net']:+}** [{r['lo']:+}, {r['hi']:+}] | {r['fee']} | {came} | {fake} |"

    head = ["| | trades | winners % | R after cost, per trade (95 %) | of which fee, R | came back % (fake) | R before fee, real (fake): difference (95 %) |",
            "|---|---|---|---|---|---|---|"]
    lines = [f"# Green-run pullback: results{' on RANDOM prices (nothing should pass)' if random else ''}", "",
             f"{res['coins']} coins, {res['weeks']} weeks ({res['train_weeks']} train). R = the amount risked on one trade. Cost 0.20 % round trip.",
             f"Signals a day across all coins (N=8, K=2): {res['signals_a_day']}.", "",
             "## His rules, not tuned", "", *head]
    for name, r in res["his"].items():
        lines += [row(f"{name}, all coins and weeks", r["all"]), row(f"{name}, unseen coins and weeks", r["unseen"])]
    lines += ["", "## Tuned: chosen on train, judged on unseen", ""]
    for name, r in res["tuned"].items():
        lines += [f"### {name}: {r['setting']}", "", *head, row("train (where it was chosen)", r["train"]), row("unseen", r["unseen"]), ""]
    lines += ["## The whole grid", "", "| zones | settings with 200+ train trades | positive on train | positive on unseen | positive on both |", "|---|---|---|---|---|"]
    lines += [f"| {n} | {g['settings']} | {g['positive_train']} | {g['positive_unseen']} | {g['positive_both']} |" for n, g in res["grid"].items()]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "study"
    if command == "fetch":
        fetch()
    else:
        study(random=sys.argv[2:] == ["random"])
