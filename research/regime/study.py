"""Which trend / chop label says something about the next 24 hours? Rules: PLAN.md.

    python research/regime/study.py fetch      15m candles of 24 coins, public, no key -> data/research/regime/
    python research/regime/study.py            writes results.json
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "positioning")]
import fetch as coins_of  # noqa: E402
from study import interval  # noqa: E402  (whole weeks resampled)

DATA = ROOT / "data" / "research" / "regime"
COINS = [*coins_of.COINS, *coins_of.SECOND]
START, MIDDLE, END = (pd.Timestamp(d, tz="UTC") for d in ("2024-12-23", "2025-12-23", "2026-12-23"))
WARM = pd.Timedelta(days=90)


def bots():
    """T01's and T03's own code; their packages are called `backend` and `core`, so they do not collide."""
    sys.path[:0] = [str(ROOT / "agents" / a) for a in ("T01_Smart_Binance_Intelligence", "T03_Strategy_Intelligence_Hub")]
    from backend.analysis import indicators
    from core.futures import mtf
    return indicators, mtf


def fetch() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    first, last = int((START - WARM).timestamp() * 1000), int(END.timestamp() * 1000)
    step = 1000 * 900_000

    def page(job):
        q = urllib.parse.urlencode({"symbol": job[0], "interval": "15m", "startTime": job[1], "endTime": min(job[1] + step, last) - 1, "limit": 1000})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(f"https://data-api.binance.vision/api/v3/klines?{q}", timeout=30) as r:
                    return [[k[0], *map(float, k[1:5])] for k in json.loads(r.read())]
            except OSError:
                time.sleep(2 * attempt + 1)
        raise OSError(job)
    with ThreadPoolExecutor(8) as pool:
        for coin in COINS:
            if not (DATA / f"{coin}.npy").exists():
                rows = [k for p in pool.map(page, [(coin + "USDT", s) for s in range(first, last, step)]) for k in p]
                np.save(DATA / f"{coin}.npy", np.array(rows))
                print(coin, len(rows), flush=True)


def candles(coin: str) -> pd.DataFrame:
    x = np.load(DATA / f"{coin}.npy")
    return pd.DataFrame(x[:, 1:], columns=["open", "high", "low", "close"], index=pd.to_datetime(x[:, 0], unit="ms", utc=True))


def bars(d: pd.DataFrame, size: str) -> pd.DataFrame:
    """Candles stamped with the moment they CLOSE: a value at time t uses nothing after t."""
    return d.resample(size, label="right", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()


def labels(d: pd.DataFrame, t01, mtf, ahead: int = 24) -> pd.DataFrame:
    """trend (1/0) of each label and the side it follows, at every full hour."""
    h1, h4, day = bars(d, "1h"), bars(d, "4h"), bars(d, "1D")
    out = pd.DataFrame(index=h1.index)
    adx = t01.adx(h4.high, h4.low, h4.close)
    out["t01_adx"] = (adx >= 20).where(adx.notna()).astype(float).reindex(out.index, method="ffill")
    side, strength = [], []
    for tf in (bars(d, "15min"), h1):  # the same steps as mtf.analyze_timeframe and MTFAnalyzer.run
        fast, slow = mtf._ema(tf.close, 9), mtf._ema(tf.close, 21)
        slope = fast.diff(3)
        s = pd.Series(np.where((fast > slow) & (slope > 0), 1, np.where((fast < slow) & (slope < 0), -1, 0)), tf.index)
        side.append(s.reindex(out.index, method="ffill"))
        strength.append(mtf._adx(tf.high, tf.low, tf.close).reindex(out.index, method="ffill"))
    a, b = side
    align = np.where((a != 0) & ((b == a) | (b == 0)), a, np.where((a == 0) & (b != 0), b, 0))
    out["t03_mtf"] = ((align != 0) & ((strength[0] + strength[1]) / 2 >= 20)).astype(float)
    ma = day.close.rolling(50).mean()
    out["t03_daily"] = (day.close > ma).where(ma.notna()).astype(float).reindex(out.index, method="ffill")
    ema = np.sign(mtf._ema(h1.close, 9) - mtf._ema(h1.close, 21))
    out["side"] = ema
    c = h1.close
    out["straight"] = (c.shift(-ahead) - c).abs() / c.diff().abs()[::-1].rolling(ahead).sum()[::-1].shift(-1)
    out["ret"] = (c.shift(-ahead) / c - 1) * 100
    return out[(out.index >= START) & (out.index < END) & (out.index.hour % 4 == 0)].dropna()


def weekly_gap(value, label, weeks, rng, draws=2000):
    """Mean of value where label = 1 less where 0, with an interval over whole weeks."""
    _, w = np.unique(weeks, return_inverse=True)
    n = w.max() + 1
    s1, c1, s0, c0 = (np.bincount(w, x, n) for x in (value * label, label, value * (1 - label), 1 - label))
    pick = rng.integers(0, n, (draws, n))
    gaps = s1[pick].sum(1) / c1[pick].sum(1) - s0[pick].sum(1) / c0[pick].sum(1)
    return s1.sum() / c1.sum() - s0.sum() / c0.sum(), *np.quantile(gaps, [.025, .975])


def judge(ahead: int) -> dict:
    t01, mtf = bots()
    d = pd.concat([labels(candles(c), t01, mtf, ahead).assign(coin=c) for c in COINS])
    weeks = ((d.index - START).days // 7).to_numpy()
    early, rng, out = d.index < MIDDLE, np.random.default_rng(10), {"rows": len(d), "straight_mean": float(d.straight.mean())}
    for name in ("t01_adx", "t03_mtf", "t03_daily"):
        lab = d[name].to_numpy()
        follow = (d.ret if name == "t03_daily" else d.ret * d.side).to_numpy()
        gap, lo, hi = weekly_gap(d.straight.to_numpy(), lab, weeks, rng)
        years = [weekly_gap(d.straight.to_numpy()[p], lab[p], weeks[p], rng, 10)[0] for p in (early, ~early)]
        fgap, flo, fhi = weekly_gap(follow, lab, weeks, rng)
        out[name] = {"trend_share": float(lab.mean()), "straight_gap": gap, "low": lo, "high": hi, "years": years,
                     "qualifies": bool(lo > 0 and min(years) > 0), "follow_in_trend": float(follow[lab == 1].mean()),
                     "follow_in_chop": float(follow[lab == 0].mean()), "follow_gap": [fgap, flo, fhi]}
    good = {k: v["straight_gap"] for k, v in out.items() if isinstance(v, dict) and v["qualifies"]}
    out["best"] = max(good, key=good.get) if good else None
    out["agree_t01_t03"] = float((d.t01_adx == d.t03_mtf).mean())
    return out


def main() -> None:
    out = {"next_24h": judge(24), "next_4h_added_later": judge(4)}  # the second after seeing the first: T03's label is a scalper's
    (Path(__file__).parent / "results.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    fetch() if sys.argv[1:] == ["fetch"] else main()
