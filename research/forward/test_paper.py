import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import paper  # noqa: E402

p, gap, s = paper.p, paper.p.gap, paper.p.s


def walk(n=9000, seed=1):
    """Random 15m candles with no pattern in them."""
    rng = np.random.default_rng(seed)
    c = np.exp(np.cumsum(rng.normal(0, 0.004, n)))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) * np.exp(np.abs(rng.normal(0, 0.002, n)))
    low = np.minimum(o, c) * np.exp(-np.abs(rng.normal(0, 0.002, n)))
    ts = pd.date_range("2026-01-01", periods=n, freq="15min")
    return pd.DataFrame({"ts": ts, "Open": o, "High": h, "Low": low, "Close": c, "Volume": 1.0})


def arr(*rows):
    return tuple(np.array(x, float) for x in zip(*rows))


def test_ccz_waits_for_the_move_away_then_wins_at_the_old_peak():
    # zone 9..10, ATR 1: candle 1 goes to 12.5, candle 2 comes back to 10, candle 3 reaches the peak again
    h, l, c = arr((10.5, 10, 10.5), (12.5, 11, 12), (11, 9.9, 10.2), (12.6, 10.1, 12.4))
    got = paper.play(h, l, c, 0, 1, 10.0, 9.0, 1.0, wait=50, stop=0.1, target=None, away=2.0)
    assert (got["status"], got["fill"], got["exit"]) == ("win", 2, 3)
    assert got["entry"] == 10.0 and got["stop"] == 8.9 and got["target"] == 12.5
    assert round(got["r"], 3) == round(2.5 / 1.1, 3)


def test_stop_wins_over_target_in_the_same_candle_and_states_without_an_end():
    h, l, c = arr((10.5, 10, 10.5), (10.2, 9.8, 10.0), (13, 8, 9))
    assert paper.play(h, l, c, 0, 1, 10.0, 9.0, 1.0, 50, 0.1, 2.0, 0)["status"] == "loss"
    h, l, c = arr((10.5, 10.2, 10.5), (10.6, 10.3, 10.5))
    assert paper.play(h, l, c, 0, 1, 10.0, 9.0, 1.0, 50, 0.1, 2.0, 0)["status"] == "waiting"
    assert paper.play(h, l, c, 0, 1, 10.0, 9.0, 1.0, 1, 0.1, 2.0, 0)["status"] == "expired"
    h, l, c = arr((10.5, 10.2, 10.5), (10.6, 9.9, 10.1), (10.7, 9.9, 10.5))
    assert paper.play(h, l, c, 0, 1, 10.0, 9.0, 1.0, 50, 0.1, 2.0, 0)["status"] == "open"


def test_a_short_is_the_long_upside_down():
    h, l, c = arr((10.5, 10, 10.5), (12.5, 11, 12), (11, 9.9, 10.2), (12.6, 10.1, 12.4))
    got = paper.play(-l, -h, -c, 0, -1, -9.0, -10.0, 1.0, 50, 0.1, None, 2.0)
    assert got["status"] == "win" and got["entry"] == -10.0 and got["target"] == -12.5


def test_same_results_as_the_two_studies():
    d = walk()
    o, h, l, c = (d[x].to_numpy(float) for x in ("Open", "High", "Low", "Close"))
    a = s.atr(h, l, c)
    seen = 0
    for x in p.patterns(o, h, l, c):
        k = x["k"]
        if not np.isfinite(a[k]):
            continue
        old = p.trade(h, l, c, k, x["dir"], x["top"], x["bottom"], a[k])
        new = paper.play(h, l, c, k, x["dir"], x["top"], x["bottom"], a[k], 50, 0.1, None, 2.0)
        if old and old.get("r") is not None:
            seen += 1
            assert abs(new["r"] - old["r"]) < 1e-9
    for g in s.fvgs(h, l, c):
        old = gap.trade(h, l, c, g["i"], g["dir"], g["top"], g["bottom"], a[g["i"]])
        new = paper.play(h, l, c, g["i"], g["dir"], g["top"], g["bottom"], a[g["i"]], 50, 0.1, 2.0, 0)
        if old and old["r2"] is not None:
            seen += 1
            assert abs(new["r"] - old["r2"]) < 1e-9
    assert seen > 500


def test_the_days_choice_does_not_see_the_future():
    d = walk()
    day = pd.Timestamp("2026-03-20")
    full = paper.all_trades(d)
    cut = paper.all_trades(d[d.ts < day])
    for name in paper.STRATEGIES:
        a, b = paper.choose(full[full.strategy == name], day), paper.choose(cut[cut.strategy == name], day)
        assert a is not None and a == b


def test_forward_ledger_keeps_what_it_said_and_counts_only_after_the_start():
    d = walk()
    start = pd.Timestamp("2026-03-20 06:00")
    early, _ = paper.forward(d[d.ts < pd.Timestamp("2026-03-23")], start)
    late, choices = paper.forward(d, start)
    assert len(early) and (late.known > start).all()
    assert {x["day"] for x in choices} >= {"2026-03-20", "2026-03-23"}
    key = ["strategy", "arm", "known", "dir", "entry"]
    done = early[early.status.isin(["win", "loss", "time"])]
    both = done.merge(late, on=key, suffixes=("", "_late"))
    assert len(both) == len(done) and (both.status == both.status_late).all()


def test_tuning_makes_no_money_on_random_prices():
    res = paper.replay(pd.concat([walk(20000, 7)]), np.random.default_rng(0))
    for name, arms in res.items():
        for arm, row in arms.items():
            assert row["n"] > 30 and row["lo"] <= 0, (name, arm, row)
