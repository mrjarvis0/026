from datetime import datetime, timedelta

import direction15 as d


def rows(n=15, up=True, good=60, start="2026-12-21T10:00"):
    """A window the rule should call: price drifting 1 %, buyers on the book, in the flow, in OI and in liquidations."""
    t0, s = datetime.strptime(start, d.FMT), 1 if up else -1
    out = []
    for i in range(n):
        p = 100 * (1 + s * 0.01 * i / n)
        out.append({"minute": (t0 + timedelta(minutes=i)).strftime(d.FMT), "coin": "X", "n": str(good),
                    "open": p, "close": p * (1 + s * 0.0005), "imbalance": 0.4 * s, "taker_buy": 0.5 + 0.2 * s,
                    "big_buy_usd": 1000 if up else 0, "big_sell_usd": 0 if up else 1000, "oi_usd": 1e6 * (1 + 0.001 * i),
                    "liq_long_usd": 0 if up else 500, "liq_short_usd": 500 if up else 0})
    return out


def test_strong_agreement_calls_the_direction_and_the_opposite_window_the_other_way():
    assert d.decide(rows(up=True))[0] == "UP"
    assert d.decide(rows(up=False))[0] == "DOWN"


def test_a_window_with_too_few_observed_minutes_is_no_call_even_when_everything_agrees():
    assert d.decide(rows(good=30))[0] == "NO CALL"
    assert d.decide(rows(n=10))[0] == "NO CALL"


def test_mixed_signals_are_no_call():
    mixed = rows(up=True)
    for r in mixed:
        r["imbalance"], r["taker_buy"], r["big_buy_usd"] = -0.4, 0.3, 0
    assert d.decide(mixed)[0] == "NO CALL"


def test_flat_move_counts_as_a_miss_and_scoreboard_scores_a_call_against_the_close_15_min_later():
    r = rows(n=30, up=True)  # 10:00 .. 10:29; the call at 10:15 uses 10:00-10:14
    by = {"X": {x["minute"]: x for x in r}}
    r[14]["close"] = 100.0
    r[29]["close"] = 100.01  # +0.01 % after the call: flat, so a miss
    s = d.score(by)
    assert s["calls"] == 1 and s["hits"] == 0
    r[29]["close"] = 101.0
    assert d.score(by)["hits"] == 1


def test_wilson_interval_brackets_the_rate():
    lo, hi = d.wilson(60, 100)
    assert 0.5 < lo < 0.6 < hi < 0.7
