"""Liquidity levels and sweeps (docs/rules/02-liquidity.md L01, L02, L03, L06) and the sweep setup (09-setups.md M03), on hand-made candles."""
import numpy as np

from agents.A009_Technical_Pattern_Intelligence import cli, liquidity as q, structure as s

HOUR, DAY = 3_600_000, 86_400_000
MONDAY = 4 * DAY  # 1970-01-05


def arrays(bars):
    a = np.array(bars, dtype=float)
    return a[:, 0], a[:, 1], a[:, 2]


def flat(n, mid=100.0):
    return [(mid + .5, mid - .5, mid)] * n  # (high, low, close): a true range of 1, so ATR stays about 1


def two_highs(second=102.0, between=None):
    bars = flat(20) + [(102, 99.5, 100)] + flat(14) + [(second, 99.5, 100)] + flat(9)
    if between:
        bars[27] = between
    return bars


def pools(bars):
    h, l, c = arrays(bars)
    return [x for x in q.equal_levels(h, l, c, s.swings(h, l), s.atr(h, l, c)) if x["kind"] == "H"]


def test_two_highs_at_one_price_are_one_level_known_when_the_second_is():
    (x,) = pools(two_highs(102.1))
    assert (x["name"], x["price"], x["from"], x["known"], x["touches"]) == ("EQH", 102.1, 20, 40, 2)


def test_highs_too_far_apart_or_with_a_close_above_between_are_not_equal():
    assert pools(two_highs(102.6)) == []
    assert pools(two_highs(102.1, between=(102.05, 99.5, 102.0))) != []  # a close below the level is fine
    assert pools(two_highs(102.0, between=(102.4, 99.5, 102.3))) == []


def test_a_third_equal_high_makes_the_same_level_stronger_not_a_second_one():
    a, b = pools(two_highs(102.0) + [(102, 99.5, 100)] + flat(9))
    assert (b["touches"], b["from"]) == (3, 20)
    assert a["until"] == b["known"]  # the first ends where the second begins, so one move past both is counted once


def test_equal_lows_are_the_mirror():
    h, l, c = arrays([(200 - lo, 200 - hi, 200 - x) for hi, lo, x in two_highs(102.1)])
    (x,) = [x for x in q.equal_levels(h, l, c, s.swings(h, l), s.atr(h, l, c)) if x["kind"] == "L"]
    assert (x["name"], round(x["price"], 6)) == ("EQL", 97.9)


def fate(after, kind="H", until=None):
    bars = flat(3) + after
    if kind == "L":
        bars = [(200 - lo, 200 - hi, 200 - x) for hi, lo, x in bars]
    h, l, c = arrays(bars)
    level = {"kind": kind, "price": 101.0 if kind == "H" else 99.0, "known": 2, "until": until}
    return q.fate(h, l, c, level)


def test_a_level_is_alive_until_price_goes_past_it():
    assert fate([(101.0, 99.5, 100.9)])["state"] == "alive"  # touching is not passing


def test_a_wick_that_closes_back_on_the_same_or_the_next_candle_is_a_sweep():
    for kind, d in (("H", -1), ("L", 1)):  # a sweep above points down, one below points up
        same = fate([(101.6, 99.5, 100.4)] + flat(1), kind)
        assert (same["state"], same["crossed"], same["at"], same["dir"]) == ("swept", 3, 3, d)
        assert round(same["extreme"], 6) == (101.6 if kind == "H" else 98.4)
        late = fate([(101.6, 99.5, 101.3), (101.9, 100, 100.5)], kind)
        assert (late["state"], late["crossed"], late["at"]) == ("swept", 3, 4)
        assert round(late["extreme"], 6) == (101.9 if kind == "H" else 98.1)


def test_two_closes_beyond_the_level_are_a_breakout():
    assert fate([(101.6, 99.5, 101.3), (101.9, 101, 101.5), (102, 99, 100)])["state"] == "broken"


def test_one_close_beyond_on_the_newest_candle_is_not_decided_yet():
    assert fate([(101.6, 99.5, 101.3)])["state"] == "testing"


def test_a_level_that_ran_out_before_it_was_reached_is_expired():
    assert fate(flat(2) + [(101.6, 99.5, 100.4)], until=5)["state"] == "expired"


def days(n, start=MONDAY):
    """Daily candles: day k has high 110 + k and low 90 - k."""
    return [[start + k * DAY, 100, 110 + k, 90 - k, 100, 1] for k in range(n)]


def test_yesterdays_and_last_weeks_high_and_low_come_from_finished_days_only():
    ts = np.array([MONDAY + 7 * DAY + i * HOUR for i in range(-24, 30)])  # Sunday, Monday and 6 hours of Tuesday
    got = {(x["name"], x["price"], x["known"], x["until"]) for x in q.prior_levels(days(8), ts)}
    assert ("PDH", 116.0, 23, 48) in got and ("PDL", 84.0, 23, 48) in got  # Sunday's, during Monday
    assert ("PDH", 117.0, 47, 54) in got                                    # Monday's, during Tuesday
    assert ("PWH", 116.0, 23, 54) in got and ("PWL", 84.0, 23, 54) in got  # the week that ended on Sunday
    assert not any(name == "PWH" and price == 117.0 for name, price, *_ in got)  # a running week has no final high


def test_a_missing_day_means_no_level_not_a_wrong_one():
    ts = np.array([MONDAY + 7 * DAY + i * HOUR for i in range(48)])
    assert not [x for x in q.prior_levels(days(8)[:3] + days(8)[4:], ts) if x["name"].startswith("PW")]


def test_a_week_already_running_when_the_chart_starts_keeps_its_level_only_if_untouched():
    ts = np.array([MONDAY + 9 * DAY + i * HOUR for i in range(24)])  # the chart starts on Wednesday
    d = days(9)
    for k in (7, 8):
        d[k][2] = 112
    assert [x["known"] for x in q.prior_levels(d, ts) if x["name"] == "PWH"] == [-1]  # known before the first candle
    d[7][2] = 130  # Monday already went past last week's high, before the chart begins
    assert not [x for x in q.prior_levels(d, ts) if x["name"] == "PWH"]


def test_a_daily_chart_gets_last_weeks_levels_but_not_yesterdays():
    ts = np.array([MONDAY + k * DAY for k in range(14)])
    assert {x["name"] for x in q.prior_levels(days(14), ts)} == {"PWH", "PWL"}


def test_levels_never_use_candles_from_the_future():
    """Cutting the chart at any candle gives the same sweeps up to there."""
    rng = np.random.default_rng(3)
    c = 100 + np.cumsum(rng.normal(size=500)) * .3
    h, l, ts = c + abs(rng.normal(size=500)) * .4, c - abs(rng.normal(size=500)) * .4, MONDAY + np.arange(500) * HOUR
    done = lambda n: {(x["name"], x["price"], x["at"]) for x in q.levels(ts[:n], h[:n], l[:n], c[:n]) if x["state"] == "swept"}  # noqa: E731
    full = done(500)
    assert len(full) > 10
    for n in (200, 333, 420):
        assert done(n) == {x for x in full if x[2] < n}


def test_what_the_chart_gets_strong_levels_and_only_the_three_nearest_swings_each_side():
    rng = np.random.default_rng(5)
    c = 100 + np.cumsum(rng.normal(size=300)) * .3
    rows = [[MONDAY + i * HOUR, x, x + .3, x - .3, x, 1] for i, x in enumerate(c)]
    out = q.chart_levels(rows)
    alive = [x for x in out if x["state"] == "alive" and x["name"] in ("BSL", "SSL")]
    assert 0 < len(alive) <= 6 and all((x["price"] > c[-1]) == (x["name"] == "BSL") for x in alive)
    assert all(x["state"] in ("alive", "testing", "swept") for x in out)
    assert all(isinstance(x["price"], float) and x["touches"] >= 1 for x in out)


def test_the_sweep_setup_needs_a_fast_break_and_a_gap_after_the_sweep():
    """M03: low swept, then within 10 candles a fast candle closes above the last swing high and leaves a gap."""
    bars = [(100.5, 99.5, 100.0)] * 20 + [(100.4, 98, 100)] + [(100.5, 99.5, 100.0)] * 6 + [(101.5, 99.6, 100)] + [(100.5, 99.5, 100.0)] * 6
    bars += [(100.2, 97.6, 99.0), (99.6, 98.8, 99.4), (102.4, 99.3, 102.3), (103, 101, 102.5)] + [(102.6, 101.5, 102.0)] * 3
    h, l, c = arrays(bars)
    o = np.r_[c[0], c[:-1]]
    sweep = {"at": 34, "crossed": 34, "dir": 1, "extreme": 97.6}
    got = q.setup(o, h, l, c, sweep, *q.context(o, h, l, c))
    assert (got["i"], got["dir"], got["entry"]) == (37, 1, 101.0)  # the near edge of the gap 99.6-101, known one candle after the break
    assert got["stop"] < 97.6
    slow = [*bars]
    slow[36] = (102.4, 97.0, 102.3)  # the same close, but the body is no longer most of the candle
    h, l, c = arrays(slow)
    assert q.setup(o, h, l, c, sweep, *q.context(np.r_[c[0], c[:-1]], h, l, c)) is None


def test_latest_adds_liquidity_and_asks_for_daily_candles_once():
    seen, end = [], MONDAY + 60 * DAY + 5 * HOUR

    def get(url):
        seen.append(url)
        step, n = (DAY, 61) if "interval=1d" in url else (HOUR, 301)
        first = end // step * step - (n - 1) * step
        return [[first + i * step, "10", str(11 + i % 7 / 10), "9", "10", "5", first + (i + 1) * step - 1] for i in range(n)]

    out = cli.latest("BTCUSDT", "1h", get=get, now_ms=end + 5)
    assert len(seen) == 2 and "interval=1d" in seen[1]
    assert {x["name"] for x in out["liquidity"]} & {"PDH", "PDL"}
    seen.clear()
    assert cli.latest("BTCUSDT", "1d", get=get, now_ms=end + 5)["liquidity"] is not None and len(seen) == 1


def test_a_failed_daily_request_leaves_the_other_marks_and_says_so():
    def get(url):
        if "interval=1d" in url:
            raise OSError("no answer")
        return [[i * HOUR, "10", "11", "9", "10", "5", (i + 1) * HOUR - 1] for i in range(301)]

    out = cli.latest("BTCUSDT", "1h", get=get, now_ms=301 * HOUR + 5)
    assert out["trend"] == "sideways" and out["liquidity_note"].startswith("Yesterday's and last week's levels are missing")
