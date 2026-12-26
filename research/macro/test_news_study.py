"""The study's own arithmetic, on prices made up here. python -m pytest research/macro"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import study as s  # noqa: E402


def world(jump_at=(), size=.02, days=400, seed=1):
    """Five-minute candles of noise; in the 30 minutes after each time in jump_at the candles are wider by `size`."""
    t0 = s.stamp("2021-01-01", "00:00")
    t = t0 + 300 * np.arange(days * 288)
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, .0005, len(t))))
    o = np.concatenate([[100], c[:-1]])
    h, low = np.maximum(o, c) * 1.0002, np.minimum(o, c) * .9998
    for j in jump_at:
        i = int((j - t0) // 300)
        h[i:i + 6] *= 1 + size
    return s.Prices(np.column_stack([t, o, h, low, c]))


DAYS = [f"2021-{m:02d}-{d:02d}" for m in range(2, 12) for d in (3, 12, 22)]


def test_clock_follows_summer_time():
    from datetime import datetime, timezone
    utc = lambda d: datetime.fromtimestamp(s.stamp(d, "08:30"), timezone.utc).strftime("%H:%M")  # noqa: E731
    assert (utc("2024-01-11"), utc("2024-07-11")) == ("13:30", "12:30")


def test_pure_noise_shows_nothing_and_a_planted_jump_is_found_in_its_window_only():
    at = [s.stamp(d, "08:30") for d in DAYS]
    calm = s.summary(s.ratios(world(), DAYS, "08:30", at, (0, 30)), .05 / 11)
    assert calm["verdict"] == "not shown"
    loud = world(at)
    assert s.summary(s.ratios(loud, DAYS, "08:30", at, (0, 30)), .05 / 11)["verdict"] == "shown"
    assert s.summary(s.ratios(loud, DAYS, "08:30", at, (-30, 0)), .05)["ratio"] < 1.5


def test_ordinary_days_carry_no_news():
    busy = sorted(s.stamp(d, "08:30") for d in ("2021-03-03", "2021-03-10"))
    assert s.stamp("2021-03-10", "08:30") not in s.ordinary("2021-03-03", "08:30", busy)
    assert len(s.ordinary("2021-03-03", "08:30", busy)) == 7


def test_one_group_per_minute_and_the_core_figure_leads():
    rows = [["2021-05-12", "Core CPI m/m", "H", "0.9%", "0.3%", ""], ["2021-05-12", "CPI m/m", "H", "0.1%", "0.2%", ""],
            ["2021-05-12", "Unemployment Claims", "H", "400K", "500K", ""], ["2021-06-10", "Core CPI m/m", "H", "0.3%", "0.3%", ""],
            ["2021-06-10", "CPI m/m", "H", "0.6%", "0.4%", ""]]
    e = s.events(rows)
    assert round(e["cpi"]["2021-05-12"], 3) == .6 and e["claims"] == {} and round(e["cpi"]["2021-06-10"], 3) == .2
    assert s.number("228K") == 228000 and s.number("-0.1%") == -.1 and s.number("") is None and s.number("5.25-5.50%") is None


def test_a_missing_candle_leaves_the_event_out():
    p = world()
    q = s.Prices(np.delete(np.column_stack([p.t, p.o, p.h, p.l, p.c]), 1000, axis=0))
    assert q.move(p.t[998], (0, 30)) is None and p.move(p.t[998], (0, 30)) is not None


def test_direction_reads_hot_as_down():
    p, up = world(), {}
    for d in DAYS:
        r = p.ret(s.stamp(d, "08:30"), (0, 30))
        up[d] = -r  # a surprise that is always the opposite of the move: hot = down
    assert s.direction(p, up, "08:30", (0, 30))["share"] == 1.0


def test_the_dollar_rule_finds_a_planted_link_and_nothing_in_noise():
    import dollar
    rng = np.random.default_rng(3)
    d = rng.normal(0, 1, 1500)
    follow = np.concatenate([[0.1], -d[:-1]]) - 3 * d          # linked the same day, and turned the next
    assert dollar.test(d, follow)["linked"]["share"] > .55
    assert dollar.test(d, rng.normal(0, 1, 1500))["all"]["verdict"] == "not shown"


def test_the_second_study_finds_a_planted_day_and_nothing_in_noise():
    import markets
    from datetime import date, timedelta
    rng = np.random.default_rng(5)
    days = [(date(2021, 1, 4) + timedelta(days=i)).isoformat() for i in range(900)]
    calm = {d: float(abs(rng.normal(1, .2))) + .1 for d in days}
    news = days[40:860:21]
    assert markets.verdict(markets.against(news, calm, set(news)))["verdict"] == "not shown"
    loud = {d: v * (2 if d in news else 1) for d, v in calm.items()}
    got = markets.verdict(markets.against(news, loud, set(news)))
    assert got["verdict"] == "shown" and 1.7 < got["ratio"] < 2.3


def test_us_news_meets_the_next_indian_trading_day():
    import markets
    trading = ["2026-12-09", "2026-12-10", "2026-12-14"]
    assert markets.shift(["2026-12-09", "2026-12-10", "2026-12-14"], trading) == ["2026-12-10", "2026-12-14"]
    assert "2026-04-13" in markets.india_cpi() and "2026-07-13" in markets.india_cpi() and "2026-02-12" in markets.india_cpi()
