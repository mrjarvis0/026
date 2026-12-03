import pandas as pd

import shadow


def test_live_positioning_is_dated_like_the_training_data():
    start = pd.Timestamp("2026-12-01", tz="UTC")
    ms = int(start.timestamp() * 1000)

    def get(url):
        field = {"openInterestHist": "sumOpenInterest", "takerlongshortRatio": "buySellRatio"}
        name = url.split("/")[-1].split("?")[0]
        return [{"timestamp": ms, field.get(name, "longShortRatio"): "2.0"}]

    m = shadow.positioning("BTCUSDT", start, start + pd.Timedelta("1h"), get=get, pause=0)
    # archive rows carry the window END and are published 5 minutes after it (lab.build)
    assert m.oi.dropna().index[0] == start + pd.Timedelta("5min")
    assert m.taker_ratio.dropna().index[0] == start + pd.Timedelta("10min")  # live taker stamps the window START


def test_direction_is_that_of_the_first_boom_inside_the_window():
    t = pd.Timestamp("2026-12-01 10:00", tz="UTC")
    booms = pd.DataFrame({"start_utc": [t, t + pd.Timedelta("3h"), t + pd.Timedelta("90min")],
                          "direction": ["PUMP", "PUMP", "DUMP"]})
    assert shadow.way_of(booms, t) == -1  # 11:30 comes before 13:00; 10:00 is not "after"
    assert shadow.way_of(booms, t + pd.Timedelta("8h")) == 0
