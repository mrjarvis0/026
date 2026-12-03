"""Boom finding and the Excel writer: synthetic data with a known answer."""
import zipfile
from xml.etree import ElementTree as ET

import numpy as np
import pandas as pd

import events
import xlsx


def frame(n=3000, freq="5min"):
    rng = np.random.default_rng(1)
    close = 2000 * np.exp(np.cumsum(rng.normal(0, 0.0008, n)))
    df = pd.DataFrame({"open": close, "high": close * 1.0004, "low": close * 0.9996, "close": close,
                       "volume": 100.0, "taker_buy": 50.0},
                      index=pd.date_range("2026-01-01", periods=n, freq=freq, tz="UTC"))
    return df


def pump(df, at, size, bars=3):
    step = (1 + size) ** (1 / bars)
    factor = np.ones(len(df))
    for i in range(1, bars + 1):
        factor[at + i:] *= step
    out = df.copy()
    for c in ("open", "high", "low", "close"):
        out[c] = df[c] * factor
    out.iloc[at + 1: at + bars + 1, out.columns.get_loc("volume")] = 900.0
    out.iloc[at + 1: at + bars + 1, out.columns.get_loc("taker_buy")] = 720.0
    return out


def test_finds_an_injected_pump_and_dump_once_each():
    df = pump(pump(frame(), 1000, 0.04), 2000, -0.05)
    found = events.find(df, "5m")
    assert [e["direction"] for e in found] == ["PUMP", "DUMP"]
    up, down = found
    assert abs(up["move_pct"] - 4.0) < 0.5 and abs(down["move_pct"] + 5.0) < 0.5
    assert up["start_utc"] == df.index[1000] and up["end_utc"] == df.index[1003]
    assert up["duration_min"] == 15 and up["volume_x"] > 5 and up["taker_buy_pct"] == 80.0


def test_quiet_market_has_no_boom():
    assert events.find(frame(), "5m") == []


def test_sudden_means_one_candle_carries_most_of_the_move():
    assert events.find(pump(frame(), 1000, 0.04, bars=1), "5m")[0]["sudden"] == "yes"
    assert events.find(pump(frame(), 1000, 0.04, bars=6), "5m")[0]["sudden"] == "no"


def test_clusters_join_the_same_move_seen_on_two_timeframes():
    t = pd.Timestamp("2026-01-05 10:00", tz="UTC")
    a = {"timeframe": "5m", "direction": "PUMP", "start_utc": t, "end_utc": t + pd.Timedelta("20min"), "move_pct": 3.0}
    b = {**a, "timeframe": "1h", "start_utc": t - pd.Timedelta("1h"), "end_utc": t + pd.Timedelta("2h"), "move_pct": 5.0}
    c = {**a, "direction": "DUMP", "move_pct": -3.0}
    far = {**a, "start_utc": t + pd.Timedelta("2D"), "end_utc": t + pd.Timedelta("2D 1h")}
    got = events.cluster([a, b, c, far])
    assert [(g["direction"], g["move_pct"], g["timeframes"]) for g in got] == [
        ("PUMP", 5.0, "5m, 1h"), ("DUMP", -3.0, "5m"), ("PUMP", 3.0, "5m")]
    assert got[0]["start_utc"] == b["start_utc"] == got[0]["first_seen_utc"] and [g["id"] for g in got] == ["E001", "E002", "E003"]


def test_xlsx_is_a_valid_package_with_the_values_in_it(tmp_path):
    path = tmp_path / "a.xlsx"
    xlsx.write(path, {"Boom list": [["when", "move %"], [pd.Timestamp("2026-01-05 10:00", tz="UTC"), -3.25],
                                    ["A & <B>", None]], "Notes": [["x"]]})
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        for name in z.namelist():
            ET.fromstring(z.read(name))  # every part is well-formed XML
        book = z.read("xl/workbook.xml").decode()
        sheet = z.read("xl/worksheets/sheet1.xml").decode()
    assert "Boom list" in book and "Notes" in book
    assert "-3.25" in sheet and "2026-01-05 10:00" in sheet and "A &amp; &lt;B&gt;" in sheet
    assert "autoFilter" in sheet and 'state="frozen"' in sheet


def test_release_times_follow_us_daylight_saving():
    import context
    cal = dict((str(at), label) for at, label in context.releases())
    assert "2026-01-13 13:30:00+00:00" in cal   # winter: 08:30 ET = 13:30 UTC
    assert "2026-07-14 12:30:00+00:00" in cal   # summer: 12:30 UTC
    assert "2026-03-18 18:00:00+00:00" in cal   # Fed, 14:00 EDT


def test_release_counts_only_around_the_move():
    import context
    at = pd.Timestamp("2026-07-14 12:30", tz="UTC")
    cal = [(at, "CPI")]
    assert context.near_release(at + pd.Timedelta("5min"), at + pd.Timedelta("1h"), cal) == ("CPI", 5.0)
    assert context.near_release(at - pd.Timedelta("2h"), at - pd.Timedelta("1h"), cal) is None
    assert context.near_release(at + pd.Timedelta("1h"), at + pd.Timedelta("2h"), cal) is None


def test_cause_tags_state_their_evidence_and_admit_not_knowing():
    import context
    dump = {"direction": "DUMP", "move_pct": -6.0}
    got = context.cause(dump, {"oi_change_pct": -7.0, "btc_move_pct": -4.0, "us_release": None})
    assert "long liquidation" in got["cause_tags"] and "poora market" in got["cause_tags"]
    assert "-7.0%" in got["evidence"]
    assert context.cause(dump, {"oi_change_pct": 0.2, "btc_move_pct": -2.5})["cause_tags"] == "saaf wajah data me nahi"


def test_hourly_features_do_not_see_the_future():
    import patterns
    rng = np.random.default_rng(2)
    idx = pd.date_range("2026-01-01", periods=12 * 24 * 20, freq="5min", tz="UTC")
    close = 2000 * np.exp(np.cumsum(rng.normal(0, 0.001, len(idx))))
    eth = pd.DataFrame({"high": close * 1.001, "low": close * 0.999, "close": close,
                        "volume": rng.lognormal(3, 0.3, len(idx)), "taker_buy": 10.0}, index=idx)
    m = pd.DataFrame({"oi": rng.uniform(90, 110, len(idx)), "long_short": 2.0, "top_long_short": 1.5,
                      "taker_ratio": 1.0}, index=idx)
    funding = pd.Series(0.0001, index=idx[::96])
    cal = [(pd.Timestamp("2026-01-18 12:30", tz="UTC"), "x")]
    full = patterns.hourly_features(eth, eth, m, funding, cal)
    at = full.index[400]
    cut = patterns.hourly_features(eth[eth.index < at], eth[eth.index < at], m[m.index <= at],
                                   funding[funding.index <= at], cal)
    pd.testing.assert_series_equal(cut.loc[at], full.loc[at], check_names=False)


def test_target_looks_only_ahead():
    import patterns
    t = pd.date_range("2026-01-01", periods=10, freq="1h", tz="UTC")
    got = patterns.target(t, pd.Series([t[5]]))
    assert got.tolist() == [0, 1, 1, 1, 1, 0, 0, 0, 0, 0]  # the 4 hours before, not the start hour itself


def test_xlsx_formulas_keep_a_cached_value(tmp_path):
    path = tmp_path / "f.xlsx"
    xlsx.write(path, {"A": [["x"], [1], [2]], "B": [["n"], [xlsx.Formula("=COUNT(A!A2:A3)", 2)]]})
    with zipfile.ZipFile(path) as z:
        sheet = z.read("xl/worksheets/sheet2.xml").decode()
    assert "<f>COUNT(A!A2:A3)</f><v>2</v>" in sheet


def test_an_events_time_is_the_time_of_the_move_it_reports():
    """Found 2026-12-01 on real data: the event showed a small early member's time beside the big
    later member's move ("+19.6 % in 2 minutes" at a time when nothing moved)."""
    t = pd.Timestamp("2020-03-12 10:00", tz="UTC")
    small = {"timeframe": "1m", "direction": "PUMP", "start_utc": t, "end_utc": t + pd.Timedelta("3min"),
             "move_pct": 1.2, "price_start": 100.0, "price_extreme": 101.2}
    big = {**small, "timeframe": "15m", "start_utc": t + pd.Timedelta("50min"), "end_utc": t + pd.Timedelta("80min"),
           "move_pct": 19.6, "price_start": 90.0, "price_extreme": 107.6}
    [got] = events.cluster([small, big])
    assert got["start_utc"] == big["start_utc"] and got["end_utc"] == big["end_utc"]
    assert got["price_start"] == 90.0 and got["move_pct"] == 19.6
    assert got["first_seen_utc"] == t and got["last_seen_utc"] == big["end_utc"]


def test_no_listed_boom_is_smaller_than_the_stated_minimum():
    """Found 2026-12-01: moving the onset later could shrink a boom below the floor (0.92 % listed
    under a 1 % rule)."""
    rng = np.random.default_rng(11)
    close = 100 * np.exp(np.cumsum(rng.standard_t(3, 60_000) * 0.0007))
    df = pd.DataFrame({"open": close, "high": close * 1.0006, "low": close * 0.9994, "close": close,
                       "volume": 1.0, "taker_buy": 0.5}, index=pd.date_range("2026-01-01", periods=60_000, freq="1min", tz="UTC"))
    found = events.find(df, "1m")
    assert len(found) > 20
    assert min(abs(e["move_pct"]) for e in found) >= 1.0


def test_cheap_coins_keep_their_price_precision():
    df = pump(frame(), 1000, 0.05)
    for c in ("open", "high", "low", "close"):
        df[c] = df[c] / 2000 * 0.5123          # an XRP-sized price
    [e] = events.find(df, "5m")
    close = df.close.loc[e["start_utc"]]
    assert abs(e["price_start"] / close - 1) < 1e-6
    assert abs(e["price_extreme"] / e["price_start"] - 1 - e["move_pct"] / 100) < 1e-4


def test_a_move_across_a_hole_in_the_data_is_not_a_boom():
    df = pump(frame(), 1000, 0.05, bars=1)
    holed = df.drop(df.index[1001:1013])        # an hour missing exactly where the price jumped
    assert events.find(holed, "5m") == []
    assert len(events.find(df, "5m")) == 1


def test_a_trimmed_boom_blocks_only_the_candles_it_finally_covers():
    """Real SOL candles, 2023-06-10 00:15-04:30 UTC. The crash at 04:15 is listed starting late (04:00);
    the 6.8 % slide 00:30 -> 02:30 before it is a boom too, and used to be blocked by the crash's untrimmed
    footprint."""
    rows = [(17.25, 17.31, 17.16, 17.21), (17.21, 17.27, 17.08, 17.20), (17.21, 17.22, 16.86, 16.92),
            (16.93, 17.32, 16.82, 17.22), (17.22, 17.23, 16.97, 17.10), (17.09, 17.15, 16.87, 16.90),
            (16.91, 17.04, 16.68, 17.00), (16.99, 17.05, 16.88, 16.98), (16.97, 16.98, 16.69, 16.78),
            (16.77, 16.79, 16.03, 16.25), (16.26, 16.46, 16.25, 16.45), (16.45, 16.58, 16.45, 16.51),
            (16.50, 16.58, 16.41, 16.44), (16.44, 16.53, 16.29, 16.46), (16.46, 16.54, 16.28, 16.29),
            (16.29, 16.47, 16.24, 16.41), (16.40, 16.40, 12.80, 13.93), (13.95, 15.00, 13.85, 14.83)]
    rng = np.random.default_rng(3)
    warm = 17.25 * np.exp(np.cumsum(rng.normal(0, 0.0049, 600)))
    warm = warm / warm[-1] * 17.25
    head = pd.DataFrame({"open": warm, "high": warm * 1.002, "low": warm * 0.998, "close": warm}, )
    tail = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
    df = pd.concat([head, tail], ignore_index=True)
    df["volume"], df["taker_buy"] = 1.0, 0.5
    df.index = pd.date_range(pd.Timestamp("2023-06-10 00:15", tz="UTC") - 600 * pd.Timedelta("15min"),
                             periods=len(df), freq="15min")
    found = events.find(df, "15m")
    slide_start = pd.Timestamp("2023-06-10 00:30", tz="UTC")
    crash = [e for e in found if e["direction"] == "DUMP" and e["start_utc"] >= pd.Timestamp("2023-06-10 04:00", tz="UTC")]
    # the onset may be trimmed later (here to 01:15), but the slide must be listed, ending at 02:30
    slide = [e for e in found if e["direction"] == "DUMP" and slide_start <= e["start_utc"] <= pd.Timestamp("2023-06-10 02:00", tz="UTC")]
    assert crash and crash[0]["move_pct"] < -20
    assert slide and 6 < abs(slide[0]["move_pct"]) < 7.5, found
