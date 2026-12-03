"""The turbulence meter: how wide the last 24 h were against this coin's own past, and how often a big
move followed such hours. It never says which way."""
import asyncio
import threading

from agents.A005_Market_Data_Intelligence.core import meter
from agents.A005_Market_Data_Intelligence.core.snapshot import build_snapshot
from agents.A005_Market_Data_Intelligence.core.state import MarketState

H = meter.HOUR_MS


def candles(widths, start=0):
    """(open_ms, high, low, close) around 100; `widths` = half-range of each hour, as a fraction."""
    return [(start + i * H, 100 * (1 + w), 100 * (1 - w), 100.0) for i, w in enumerate(widths)]


def now_for(c):
    return c[-1][0] + H + 60_000  # one minute after the last candle closed


QUIET_AND_WILD = ([0.001] * 20 * 24 + [0.04] * 48) * 6  # 132 days: mostly quiet, some wild stretches


def test_range_needs_24_unbroken_hours():
    c = candles([0.01] * 30)
    r = meter.ranges(c)
    assert r[22] is None and round(r[23], 4) == round(101 / 99 - 1, 4)
    gap = c[:26] + [(c[-1][0] + 5 * H, 101, 99, 100)]
    assert meter.ranges(gap)[-1] is None  # a hole in the hours: unknown, not stitched


def test_a_big_move_is_seen_in_either_direction_and_unknown_at_the_edge():
    c = candles([0.001] * 12)
    c[3] = (c[3][0], 104.0, 99.9, 100.0)
    c[9] = (c[9][0], 100.1, 96.0, 100.0)
    f = meter.followed(c, 0.03)
    assert f[0] is True and f[2] is True and f[3] is False  # hour 3's own spike is not "ahead" of it
    assert f[5] is True  # the drop counts the same as the jump
    assert f[8] is None and f[11] is None  # fewer than 4 hours ahead


def test_after_a_wild_day_the_meter_reads_very_high_with_that_coins_own_past():
    widths = []  # 30 stretches of 20 quiet days then 2 wild ones, each wilder than the one before
    for k in range(30):
        widths += [0.001] * 20 * 24 + [0.02 + 0.002 * k] * 48
    c = candles(widths + [0.09] * 24)
    m = meter.read(c, now_for(c), 3.0)
    assert m["level"] == "very high" and m["above_pct"] > 90 and m["history_days"] >= 90
    assert m["followed_pct"] > m["any_hour_pct"] > 0 and m["days"] >= meter.MIN_LEVEL_DAYS
    assert m["as_of_ms"] == c[-1][0] + H and m["ahead_h"] == 4 and m["move_pct"] == 3.0
    assert "direction" not in m and "way" not in m


def test_a_quiet_day_reads_calm():
    c = candles(QUIET_AND_WILD + [0.0005] * 48)
    assert meter.read(c, now_for(c), 3.0)["level"] == "calm"


def test_the_open_candle_is_ignored_and_stale_or_short_history_gives_nothing():
    c = candles(QUIET_AND_WILD)
    live = c + [(c[-1][0] + H, 200.0, 50.0, 100.0)]  # still open: must not count
    assert meter.read(live, now_for(c), 3.0) == meter.read(c, now_for(c), 3.0)
    assert meter.read(c, now_for(c) + 3 * H, 3.0) is None
    assert meter.read(c[:60 * 24], now_for(c[:60 * 24]), 3.0) is None


def test_a_rarely_seen_level_gives_no_frequency():
    c = candles([0.001] * 150 * 24 + [0.05] * 24)  # no wild hour ever had its outcome observed
    m = meter.read(c, now_for(c), 3.0)
    assert m["level"] == "very high" and m["followed_pct"] is None


def _rows(c):
    return [[t, "100", str(h), str(low), str(close)] for t, h, low, close in c]


def test_poll_backfills_in_pages_then_only_asks_again_after_the_next_hour():
    m = MarketState()
    m.set_symbols(["BTC/USDT"])
    m.set_light(["SOL/USDT"])
    c = candles(QUIET_AND_WILD, start=1_000 * H)
    clock = [now_for(c) / 1000]
    asked = []

    def fetch(pair, start_ms):
        asked.append((pair, start_ms))
        return _rows([x for x in c if x[0] >= start_ms][:1000])

    async def go():
        stop = asyncio.Event()
        task = asyncio.create_task(meter.run_meter(m, stop, 3.0, fetch=fetch, clock=lambda: clock[0]))
        for _ in range(500):
            if m.symbols["BTC/USDT"].meter:
                break
            await asyncio.sleep(0.01)
        first = len(asked)
        await asyncio.sleep(1.5)  # same hour: nothing more to ask
        assert len(asked) == first
        c.append((c[-1][0] + H, 100.1, 99.9, 100.0))
        clock[0] += 3600
        for _ in range(500):
            if m.symbols["BTC/USDT"].meter["as_of_ms"] == c[-1][0] + H:
                break
            await asyncio.sleep(0.01)
        stop.set()
        await asyncio.wait_for(task, 5)

    asyncio.run(go())
    assert {p for p, _ in asked} == {"BTCUSDT"} and len(asked) >= 4  # 3168 hours = 4 pages, full tier only
    assert asked[-1][1] == c[-2][0] + H  # the refresh asked only for what was missing
    assert m.symbols["BTC/USDT"].meter["as_of_ms"] == c[-1][0] + H


def test_snapshot_shows_the_meter_only_while_current():
    m = MarketState()
    m.set_symbols(["BTC/USDT"])
    m.symbols["BTC/USDT"].meter = {"level": "calm", "as_of_ms": 10 * H}
    assert build_snapshot(m, 10 * H + 60_000)["symbols"]["BTC/USDT"]["turbulence"]["level"] == "calm"
    assert build_snapshot(m, 13 * H)["symbols"]["BTC/USDT"]["turbulence"] is None


def test_a_slow_history_for_one_coin_does_not_hold_back_another():
    m = MarketState()
    m.set_symbols(["BTC/USDT", "ETH/USDT"])
    c = candles(QUIET_AND_WILD, start=1_000 * H)
    release = threading.Event()

    def fetch(pair, start_ms):
        if pair == "BTCUSDT":
            release.wait(5)  # a slow download
        return _rows([x for x in c if x[0] >= start_ms][:1000])

    async def go():
        stop = asyncio.Event()
        task = asyncio.create_task(meter.run_meter(m, stop, 3.0, fetch=fetch, clock=lambda: now_for(c) / 1000))
        for _ in range(300):
            if m.symbols["ETH/USDT"].meter:
                break
            await asyncio.sleep(0.01)
        got = (m.symbols["ETH/USDT"].meter, m.symbols["BTC/USDT"].meter)
        release.set()
        stop.set()
        await asyncio.wait_for(task, 5)
        return got

    eth, btc = asyncio.run(go())
    assert eth and btc is None
