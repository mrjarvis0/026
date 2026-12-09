"""The replay must do exactly what the pre-registration says. python -m pytest research/t01_study -q"""
import numpy as np
import pytest

import replay
from backend.trading import fees

N, W = 300, 250   # bars, warm-up skipped by the replay


def path(prices=None, bars=N):
    """open = previous close, tiny wicks, flat price 100 unless `prices` overrides {bar: (o,h,l,c)}."""
    o = np.full(bars, 100.0); h = o + 0.01; l = o - 0.01; c = o.copy()
    for k, (a, b, d, e) in (prices or {}).items():
        o[k], h[k], l[k], c[k] = a, b, d, e
    atr = np.full(bars, 2.0)                 # 2 % of price: target 6 %, passes the 0.6 % fee gate
    score = np.zeros(bars)
    return o, h, l, c, atr, score


def run(o, h, l, c, atr, score, **kw):
    return replay.simulate(o, h, l, c, atr, score, threshold=2.0, warmup=W, **kw)


def test_target_is_hit_and_pays_the_fee_math():
    o, h, l, c, atr, s = path({W + 3: (100, 107, 100, 106)})
    s[W + 1] = 3                              # buy signal on a closed bar -> fill at the NEXT open
    [t] = run(o, h, l, c, atr, s)["trades"]
    entry, target = 100.0, 100.0 + 3.0 * 2.0
    assert t["reason"] == "take_profit" and t["entry"] == entry and t["exit"] == pytest.approx(target)
    assert t["pnl"] == pytest.approx(fees.round_trip_pnl(entry, target, t["qty"], 0.001)[0])


def test_stop_wins_when_one_bar_touches_both():
    o, h, l, c, atr, s = path({W + 2: (100, 110, 90, 100)})
    s[W + 1] = 3
    [t] = run(o, h, l, c, atr, s)["trades"]
    assert t["reason"] == "stop_loss" and t["exit"] == pytest.approx(100.0 - 1.5 * 2.0)


def test_a_gap_below_the_stop_fills_at_the_open():
    o, h, l, c, atr, s = path({W + 3: (90, 91, 89, 90)})     # bought at 100 on bar W+2, then it opens at 90
    s[W + 1] = 3
    [t] = run(o, h, l, c, atr, s)["trades"]
    assert t["entry"] == 100.0 and t["reason"] == "stop_loss" and t["exit"] == 90.0


def test_sell_signal_exits_at_the_next_open():
    o, h, l, c, atr, s = path({W + 5: (101, 101.1, 100.9, 101)})
    s[W + 1], s[W + 4] = 3, -3
    [t] = run(o, h, l, c, atr, s)["trades"]
    assert t["reason"] == "signal_sell" and t["exit"] == 101.0


def test_fee_gate_blocks_a_target_that_cannot_pay_and_gate_off_lets_it_in():
    o, h, l, c, atr, s = path()
    atr[:] = 0.05                              # target 0.15 % < 0.6 %
    s[W + 1] = 3
    assert run(o, h, l, c, atr, s)["trades"] == []
    assert len(run(o, h, l, c, atr, s, gate=False)["trades"]) == 1


def test_slippage_makes_the_same_trade_worse():
    o, h, l, c, atr, s = path({W + 3: (100, 107, 100, 106)})
    s[W + 1] = 3
    free = run(o, h, l, c, atr, s)["trades"][0]["pnl"]
    assert run(o, h, l, c, atr, s, slip=0.0005)["trades"][0]["pnl"] < free


def test_open_trade_at_the_end_is_closed_at_the_last_close():
    o, h, l, c, atr, s = path()
    s[N - 5] = 3
    [t] = run(o, h, l, c, atr, s)["trades"]
    assert t["reason"] == "end_of_data" and t["exit"] == c[-1]


def test_the_future_cannot_change_an_earlier_decision():
    o, h, l, c, atr, s = path({W + 3: (100, 107, 100, 106)})
    s[W + 1] = 3
    first = run(o, h, l, c, atr, s)["trades"][0]
    o2, h2, l2, c2 = o.copy(), h.copy(), l.copy(), c.copy()
    o2[W + 20:], h2[W + 20:], l2[W + 20:], c2[W + 20:] = 500.0, 501.0, 499.0, 500.0
    assert run(o2, h2, l2, c2, atr, s)["trades"][0] == first


def test_entries_are_refused_while_the_gate_is_closed():
    o, h, l, c, atr, s = path()
    s[W + 1] = 3
    allow = np.ones(N, bool); allow[W + 1] = False
    assert run(o, h, l, c, atr, s, allow=allow)["trades"] == []
    assert len(run(o, h, l, c, atr, s, allow=np.ones(N, bool))["trades"]) == 1


def test_a_forced_exit_closes_at_the_next_open():
    o, h, l, c, atr, s = path({W + 6: (102, 102.1, 101.9, 102)})
    s[W + 1] = 3
    off = np.zeros(N, bool); off[W + 5] = True
    [t] = run(o, h, l, c, atr, s, force_exit=off)["trades"]
    assert t["reason"] == "trend_off" and t["exit"] == 102.0
