"""Behavior tests for build/write/read of the live.json snapshot."""
import json
import os
import threading

from agents.A005_Market_Data_Intelligence.core import snapshot as snap
from agents.A005_Market_Data_Intelligence.core.snapshot import build_snapshot, read_snapshot, write_snapshot
from agents.A005_Market_Data_Intelligence.core.state import MarketState


def _k(t, c="100", v="1", V="0.5"):
    return {"t": t, "o": c, "h": c, "l": c, "c": c, "v": v, "V": V}


def test_snapshot_schema_and_stale_ms():
    m = MarketState()
    m.feed_state, m.feed_since = "live", "2026-11-04T00:00:00Z"
    s = m.symbol("BTC/USDT")
    s.on_kline(_k(1_000, c="100"), 1_500)
    s.on_depth([["99", "2"]] * 12 + [["1", "1"]] * 3, [["101", "1"]] * 12, 3_000)
    out = build_snapshot(m, 10_000)
    assert out["schema"] == 1 and out["as_of"].startswith("1970-01-01T00:00:10")
    assert out["feed"]["state"] == "live" and out["feed"]["since"] == "2026-11-04T00:00:00Z"
    row = out["symbols"]["BTC/USDT"]
    assert row["stale_ms"] == 7000
    assert row["price"] == 100.0 and row["bid"] == 99.0 and row["ask"] == 101.0
    assert len(row["book"]["bids"]) == 12 and row["book"]["asks"][0] == [101.0, 1.0]
    for key in ("ts_ms", "spread_bps", "imbalance_10", "taker_buy_ratio_10s", "ret_1s", "ret_10s",
                "ret_1m", "vol_1m", "volume_burst_z", "rel_strength_vs_btc_1m", "spread_bps_median_15m"):
        assert key in row
    json.dumps(out)


def test_snapshot_values_none_not_zero_when_insufficient():
    m = MarketState()
    s = m.symbol("BTC/USDT")
    s.on_kline(_k(1_000), 1_500)
    s.on_kline(_k(2_000), 2_500)
    row = build_snapshot(m, 3_000)["symbols"]["BTC/USDT"]
    assert row["vol_1m"] is None and row["ret_1m"] is None and row["volume_burst_z"] is None
    assert row["spread_bps_median_15m"] is None and row["bid"] is None and row["imbalance_10"] is None


def test_rel_strength_uses_btc_when_present_else_none():
    m = MarketState()
    for sym, step in (("BTC/USDT", 0.01), ("ETH/USDT", 0.02)):
        s = m.symbol(sym)
        for i in range(61):
            s.on_kline(_k(i * 1000, c=str(100 + step * i)), i * 1000 + 100)
    rows = build_snapshot(m, 61_000)["symbols"]
    assert rows["BTC/USDT"]["rel_strength_vs_btc_1m"] == 0.0
    assert rows["ETH/USDT"]["rel_strength_vs_btc_1m"] > 0
    m.set_symbols(["ETH/USDT"])
    assert build_snapshot(m, 61_000)["symbols"]["ETH/USDT"]["rel_strength_vs_btc_1m"] is None


def test_spread_median_after_60_samples():
    m = MarketState()
    s = m.symbol("BTC/USDT")
    for i in range(60):
        s.on_depth([["99", "1"]], [["101", "1"]], 1_000 * i)
    assert build_snapshot(m, 60_000)["symbols"]["BTC/USDT"]["spread_bps_median_15m"] is not None


def test_write_is_atomic_and_reader_never_sees_partial(tmp_path):
    path = tmp_path / "live.json"
    payload = {"schema": 1, "pad": "x" * 20_000}
    write_snapshot(payload, path)
    stop = threading.Event()

    def writer():
        for _ in range(200):
            write_snapshot(payload, path)
        stop.set()

    t = threading.Thread(target=writer)
    t.start()
    seen = 0
    while not stop.is_set():
        got = read_snapshot(path)
        assert got is None or got == payload
        seen += 1
    t.join()
    assert seen > 0 and read_snapshot(path) == payload
    assert [p.name for p in tmp_path.iterdir()] == ["live.json"]


def test_read_returns_none_on_corrupt_file(tmp_path):
    p = tmp_path / "live.json"
    assert read_snapshot(p) is None
    p.write_text('{"schema": 1, "sym', encoding="utf-8")
    assert read_snapshot(p) is None
    p.write_text("[1, 2]", encoding="utf-8")
    assert read_snapshot(p) is None


def test_write_retries_on_permission_error(tmp_path, monkeypatch):
    real, calls = os.replace, {"n": 0}

    def flaky(src, dst):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise PermissionError("locked")
        return real(src, dst)

    monkeypatch.setattr(snap.os, "replace", flaky)
    monkeypatch.setattr(snap.time, "sleep", lambda s: None)
    p = tmp_path / "sub" / "live.json"
    write_snapshot({"schema": 1}, p)
    assert calls["n"] == 3 and read_snapshot(p) == {"schema": 1}
