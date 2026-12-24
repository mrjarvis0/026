"""Fair value gaps, swings, trend, breakouts and their outcomes, on hand-made candles."""
import numpy as np
import pytest

from agents.A009_Technical_Pattern_Intelligence import cli, structure as s

FLAT = [(100.5, 99.5, 100.0)] * 20  # (high, low, close): 20 quiet candles so ATR is about 1


def arrays(bars):
    a = np.array(bars, dtype=float)
    return a[:, 0], a[:, 1], a[:, 2]


def mirror(bars):
    return [(200 - lo, 200 - hi, 200 - c) for hi, lo, c in bars]


def walk(n=600, seed=1):
    rng = np.random.default_rng(seed)
    c = 100 + np.cumsum(rng.normal(0, 1, n))
    o = np.r_[100.0, c[:-1]]
    return np.maximum(o, c) + rng.random(n), np.minimum(o, c) - rng.random(n), c


def zigzag(points, leg=6):
    p = np.concatenate([np.linspace(a, b, leg, endpoint=False) for a, b in zip(points, points[1:])])
    return p + 0.2, p - 0.2, p


GAP_UP = FLAT + [(101, 100, 100.8), (104, 100.4, 103.8), (105, 102.5, 104.5)]


def test_bullish_gap_zone_runs_from_first_high_to_third_low():
    (g,) = s.fvgs(*arrays(GAP_UP))
    assert (g["i"], g["dir"], g["bottom"], g["top"]) == (22, 1, 101, 102.5)


def test_bearish_gap_is_the_mirror():
    (g,) = s.fvgs(*arrays(mirror(GAP_UP)))
    assert (g["i"], g["dir"], g["bottom"], g["top"]) == (22, -1, 97.5, 99)


def test_gap_under_a_quarter_atr_is_ignored():
    assert s.fvgs(*arrays(GAP_UP[:-1] + [(105, 101.1, 104.5)])) == []


def test_nothing_uses_a_future_candle():
    h, l, c = walk()
    assert len(s.fvgs(h, l, c)) > 5 and len(s.breakouts(h, l, c)) > 5
    for n in (60, 200, 421):
        assert s.fvgs(h[:n], l[:n], c[:n]) == [g for g in s.fvgs(h, l, c) if g["i"] < n]
        assert s.breakouts(h[:n], l[:n], c[:n]) == [b for b in s.breakouts(h, l, c) if b["i"] < n]
        assert s.swings(h[:n], l[:n]) == [w for w in s.swings(h, l) if w["known"] < n]
        assert list(s.trend(h[:n], l[:n])) == list(s.trend(h, l)[:n])


def test_higher_highs_and_higher_lows_are_an_uptrend():
    h, l, _ = zigzag([100, 110, 104, 116, 108, 122, 114, 126])
    assert s.trend(h, l)[-1] == 1


def test_lower_highs_and_lower_lows_are_a_downtrend():
    h, l, _ = zigzag([126, 116, 122, 110, 118, 104, 112, 100])
    assert s.trend(h, l)[-1] == -1


def test_breakout_needs_a_close_not_a_wick_and_counts_once():
    def bar(top, close=None):
        return (100 + top, 99 + top if close is None else 100 + close - 0.5, 99.5 + top if close is None else 100 + close)
    bars = [(101, 100, 100.5)] * 20 + [bar(t) for t in (1, 2, 3, 4, 5, 10, 5, 4, 3, 2, 1)] + [bar(11, 9), bar(12), bar(13)]
    (b,) = [x for x in s.breakouts(*arrays(bars)) if x["dir"] == 1]
    assert (b["i"], b["from"], b["level"]) == (32, 25, 110)


def test_outcome_offsets_and_break():
    h, l, c = arrays([(104, 103, 103.5), (110, 101.8, 103), (102.5, 101.4, 101.8), (101.9, 100.9, 100.95)])
    o = s.outcome(h, l, c, 0, 1, 102, 101, 1.0)
    assert (o["touch"], o["half"], o["full"], o["react"]) == (1, 2, 3, "break")  # candle 1's high of 110 is no bounce


def test_outcome_bounce_and_both_in_one_candle_counts_as_break():
    head = [(104, 103, 103.5), (102.5, 101.8, 102.2)]
    assert s.outcome(*arrays(head + [(103.2, 102, 103)]), 0, 1, 102, 101, 1.0)["react"] == "bounce"
    assert s.outcome(*arrays(head + [(103.5, 100, 100.5)]), 0, 1, 102, 101, 1.0)["react"] == "break"


def test_outcome_is_unknown_when_the_data_ends_too_soon():
    o = s.outcome(*arrays([(104, 103, 103.5), (102.5, 101.8, 102.2)]), 0, 1, 102, 101, 1.0)
    assert o["react"] is None and o["follow"] is None


def test_outcome_of_a_bearish_zone_is_the_mirror():
    bars = mirror([(104, 103, 103.5), (102.5, 101.8, 102.2), (103.2, 102, 103)])
    o = s.outcome(*arrays(bars), 0, -1, 99, 98, 1.0)
    assert (o["touch"], o["react"]) == (1, "bounce")


def test_breakout_follow_through_and_failure():
    start = [(104, 103, 103.5)]
    assert s.outcome(*arrays(start + [(104.6, 103, 104)]), 0, 1, 102, 102, 1.0)["follow"] == "went"
    assert s.outcome(*arrays(start + [(103.8, 101.5, 101.9)]), 0, 1, 102, 102, 1.0)["follow"] == "failed"


def test_fib_band_is_50_to_618_of_the_leg():
    h = np.array([101.0, 105, 110, 108, 106, 106, 105])
    l = np.array([100.0, 101, 106, 106, 105, 105, 104])
    sw = [{"i": 0, "kind": "L", "price": 100.0, "known": 5}]
    assert s.in_fib_band(h, l, {"i": 6, "dir": 1, "top": 104.5, "bottom": 104.0}, sw) is True
    assert s.in_fib_band(h, l, {"i": 6, "dir": 1, "top": 108.5, "bottom": 108.0}, sw) is False
    assert s.in_fib_band(h, l, {"i": 4, "dir": 1, "top": 104.5, "bottom": 104.0}, sw) is None  # swing not known yet


def test_analyse_reports_a_filled_gap():
    bars = GAP_UP + [(104.6, 100.0, 100.2)]
    out = s.analyse([[i * 60000, c, hi, lo, c, 1.0] for i, (hi, lo, c) in enumerate(bars)])
    (z,) = [z for z in out["zones"] if z["dir"] == 1]
    assert (z["state"], z["filled_i"]) == ("filled", 23)
    assert out["trend"] in ("up", "down", "sideways")


def test_latest_uses_only_finished_candles():
    hour = 3_600_000
    rows = [[i * hour, "10", "11", "9", "10", "5", (i + 1) * hour - 1] for i in range(302)]  # the last one is still forming
    seen = []
    out = cli.latest("BTCUSDT", "1h", get=lambda url: seen.append(url) or rows, now_ms=301 * hour + 5)
    assert len(out["candles"]) == 300 and out["candles"][-1][0] == 300 * hour
    assert "symbol=BTCUSDT&interval=1h" in seen[0] and out["trend"] == "sideways"


def test_latest_reads_the_perpetual_from_the_futures_host_and_says_so():
    hour = 3_600_000
    rows = [[i * hour, "10", "11", "9", "10", "5", (i + 1) * hour - 1] for i in range(30)]
    seen = []
    out = cli.latest("1000PEPEUSDT", "1h", get=lambda url: seen.append(url) or rows, now_ms=31 * hour, market="perp")
    assert seen[0] == "https://fapi.binance.com/fapi/v1/klines?symbol=1000PEPEUSDT&interval=1h&limit=301" and all("/fapi.binance.com/" in x for x in seen)
    assert out["market"] == "perp"
    assert cli.latest("BTCUSDT", "1h", get=lambda url: rows, now_ms=31 * hour)["market"] == "spot"


def test_a_coin_with_a_name_in_another_script_is_asked_for_in_a_plain_address():
    hour, seen = 3_600_000, []
    rows = [[i * hour, "10", "11", "9", "10", "5", (i + 1) * hour - 1] for i in range(30)]
    out = cli.latest("币安人生USDT", "1h", get=lambda url: seen.append(url) or rows, now_ms=31 * hour)
    assert out["symbol"] == "币安人生USDT" and all(url.isascii() for url in seen)


def test_latest_refuses_an_unknown_market():
    with pytest.raises(ValueError):
        cli.latest("BTCUSDT", "1h", get=lambda url: [], market="stock")


def test_latest_refuses_an_odd_coin_or_timeframe():
    for bad in (("BTC/USDT&x=1", "1h"), ("BTCUSDT", "2h")):
        with pytest.raises(ValueError):
            cli.latest(*bad, get=lambda url: [])
