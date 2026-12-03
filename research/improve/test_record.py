import csv

import record


def snap(second, price=100.0, stale_ms=100, trades=(), depth=True):
    at = f"2026-12-03T10:{second // 60:02d}:{second % 60:02d}.200000+00:00"
    spot = {"price": price, "stale_ms": stale_ms, "spread_bps": 1.0, "imbalance_10": 0.5 if second % 2 else -0.1,
            "taker_buy_ratio_10s": 0.4, "volume_burst_z": float(second % 7),
            "flow": {"delta_1m_usd": 1000.0 + second, "large_trades": list(trades)},
            "depth_profile": {"bid_usd_0_2pct": 5.0, "ask_usd_0_2pct": 6.0, "bid_usd_1pct": 7.0, "ask_usd_1pct": 8.0}
            if depth else None}
    fut = {"imbalance_10": 0.2, "basis_bps": -2.0, "funding_rate": 0.0001, "open_interest_usd": 9.0,
           "long_short_ratio": 2.0, "liquidations_5m": {"long_usd": 11.0, "short_usd": 12.0, "observed_s": 300}}
    return {"as_of": at, "symbols": {"BTC/USDT": spot}, "futures": {"symbols": {"BTC/USDT": fut}}}


def test_a_minute_closes_when_the_next_one_starts_and_counts_only_fresh_distinct_seconds():
    c = record.Collector()
    assert c.add(snap(0, price=100)) == [] and c.add(snap(1, price=104)) == []
    assert c.add(snap(1, price=104)) == []  # the same snapshot read twice
    c.add(snap(2, price=50, stale_ms=9000))  # stale: not observed
    c.add(snap(3, price=99))
    (row,) = c.add(snap(60))
    assert row["minute"] == "2026-12-03T10:00" and row["coin"] == "BTC" and row["n"] == 3
    assert (row["open"], row["high"], row["low"], row["close"]) == (100, 104, 99, 99)
    assert round(row["imbalance"], 4) == round((-0.1 + 0.5 + 0.5) / 3, 4)
    assert row["delta_usd"] == 1003.0 and row["volume_z_max"] == 3.0 and row["liq_long_usd"] == 11.0
    assert row["bid_usd_1"] == 7.0 and row["oi_usd"] == 9.0


def test_large_trades_count_once_and_only_in_their_own_minute():
    ms = lambda second: 1_796_292_000_000 + second * 1000  # 2026-12-03T10:00:00Z
    buy = {"ms": ms(5), "side": "buy", "price": 100.0, "qty": 2000.0, "usd": 200_000.0}
    sell = {"ms": ms(6), "side": "sell", "price": 100.0, "qty": 3000.0, "usd": 300_000.0}
    old = {**buy, "ms": ms(-30)}
    c = record.Collector()
    c.add(snap(5, trades=[buy, old]))
    c.add(snap(6, trades=[sell, buy, old]))
    (row,) = c.add(snap(61, trades=[sell, buy]))
    assert row["big_buy_usd"] == 200_000.0 and row["big_sell_usd"] == 300_000.0


def test_what_was_not_observed_stays_empty():
    c = record.Collector()
    c.add(snap(0, depth=False))
    (row,) = c.add(snap(60))
    assert row["bid_usd_1"] is None and row["spread_bps"] == 1.0
    c2 = record.Collector()
    c2.add(snap(0, stale_ms=9000))
    assert c2.add(snap(60, stale_ms=9000)) == []  # a minute with nothing observed gets no row


def test_rows_append_under_one_header_and_status_counts_good_minutes(tmp_path):
    c = record.Collector()
    for second in range(0, 55):
        c.add(snap(second))
    first = c.add(snap(60))
    second_rows = c.add(snap(120))  # only one second observed in minute 1
    record.write(first, tmp_path)
    record.write(second_rows, tmp_path)
    with open(tmp_path / "2026-12-03.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert [r["minute"][-5:] for r in rows] == ["10:00", "10:01"] and rows[0]["n"] == "55"
    assert record.status(tmp_path) == {"2026-12-03": {"BTC": {"minutes": 2, "good": 1}}}
