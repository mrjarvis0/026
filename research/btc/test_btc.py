"""BTC study: address book parsing, chain-transaction netting, and the second reading of the boom rule."""
import numpy as np
import pandas as pd

import addressbook
import booms
import fetch_chain

A = "1Kr6QSydW9bFQG1mXiPNNu6WpJGmUa9i1g"
B = "3JZq4atUahhuA9rLhXLMhhTo133J9rF97j"
C = "bc1qgdjqv0av3q56jvd82tkdjpy7gdp9ut8tlqmgrpmv24sq90ecnvqqjwvw97"


def test_address_book_keeps_who_published_each_address():
    text = f'const lbank = ["{A}"];\nmodule.exports = {{ elSalvador: [\n // note\n "{B}", ], owners: ["{C}"] }}'
    assert addressbook.parse_index(text) == {A: "lbank", B: "elSalvador"}
    assert addressbook.parse_bitfinex(f"{A} - BTC hot wallet\n0xabc - ETH\n{C} - BTC cold wallet\n") == {
        A: "bitfinex (hot)", C: "bitfinex (cold)"}


def test_net_effect_of_a_transaction_counts_change_back_to_itself():
    tx = {"txid": "t", "status": {"block_time": 1700000000, "confirmed": True},
          "vin": [{"prevout": {"scriptpubkey_address": A, "value": 1000_0000_0000}}],
          "vout": [{"scriptpubkey_address": B, "value": 600_0000_0000},
                   {"scriptpubkey_address": C, "value": 100_0000_0000},
                   {"scriptpubkey_address": A, "value": 299_0000_0000}]}
    got = fetch_chain.compact(tx, A)
    assert got["net_btc"] == -701.0 and got["other"] == B and got["other_btc"] == 600.0
    received = fetch_chain.compact(tx, B)
    assert received["net_btc"] == 600.0 and received["other"] == A


def test_second_reading_of_the_rule_agrees_with_the_finder_on_a_planted_boom():
    import events
    rng = np.random.default_rng(1)
    close = 20000 * np.exp(np.cumsum(rng.normal(0, 0.001, 2000)))
    close[1000:] *= 1.08
    df = pd.DataFrame({"open": close, "high": close * 1.0005, "low": close * 0.9995, "close": close,
                       "volume": 1.0, "taker_buy": 0.5},
                      index=pd.date_range("2021-01-01", periods=2000, freq="1h", tz="UTC"))
    inside = booms.qualifying(df, "1h")
    found = events.find(df, "1h")
    assert inside[1000] and not inside[500] and len(found) == 1
    assert found[0]["start_utc"] == df.index[999]


def test_hourly_signals_use_only_what_existed_then():
    import signals
    rng = np.random.default_rng(4)
    idx = pd.date_range("2021-01-01", periods=24 * 120, freq="1h", tz="UTC")
    close = 30000 * np.exp(np.cumsum(rng.normal(0, 0.004, len(idx))))
    candles = pd.DataFrame({"high": close * 1.002, "low": close * 0.998, "close": close, "volume": rng.lognormal(5, 0.3, len(idx)),
                            "quote": 1e6, "trades": rng.integers(100, 200, len(idx)), "taker_buy": 50.0}, index=idx)
    m = pd.DataFrame({"oi": rng.uniform(9, 11, len(idx)), "top_ls": 1.2, "all_ls": 1.5, "taker_ratio": 1.0}, index=idx)
    fund = pd.Series(0.0001, index=idx[::8])
    weeks = pd.date_range("2021-01-05", periods=16, freq="7D", tz="UTC")
    cot = pd.DataFrame({"report_date": weeks, "public_from": weeks + pd.Timedelta("93h"), "open_interest": 100.0,
                        **{f"{w}_{s}": rng.uniform(1, 40, 16) for w in ("asset_mgr", "lev_funds", "dealer") for s in ("long", "short")}})
    days = pd.date_range("2021-01-01", periods=120, freq="1D", tz="UTC")
    chain = pd.DataFrame({"FlowInExNtv": rng.uniform(1, 2, 120), "FlowOutExNtv": rng.uniform(1, 2, 120),
                          "SplyExNtv": rng.uniform(5, 6, 120), "onchain_value_btc": rng.uniform(1, 2, 120)}, index=days)
    moves = pd.DataFrame({"time": [idx[1000] + pd.Timedelta("10min"), idx[2000]], "net_btc": [-900.0, 800.0],
                          "internal": [False, False]})
    full, groups = signals.build(candles, m, fund, cot, chain, moves)
    t = idx[1500]
    cut, _ = signals.build(candles[candles.index <= t], m[m.index <= t], fund[fund.index <= t],
                           cot[cot.public_from <= t], chain[chain.index + pd.Timedelta("1D") <= t],
                           moves[moves.time < t])
    pd.testing.assert_series_equal(cut.loc[t], full.loc[t], check_names=False, atol=1e-9)
    # a whale move is not visible before the hour after it
    assert full.loc[idx[1001], "whale_moves_6h"] == 0 and full.loc[idx[1002], "whale_moves_6h"] == 1
    assert set(groups) == {"market", "smart", "whale"} and len(groups["smart"]) >= 12


def test_blockchain_com_format_gives_the_same_record():
    tx = {"hash": "t", "time": 1700000000, "block_height": 1,
          "inputs": [{"prev_out": {"addr": A, "value": 1000_0000_0000}}],
          "out": [{"addr": B, "value": 600_0000_0000}, {"addr": C, "value": 100_0000_0000}, {"addr": A, "value": 299_0000_0000}]}
    got = fetch_chain.compact_bc(tx, A)
    assert got["net_btc"] == -701.0 and got["other"] == B and got["other_btc"] == 600.0


def test_watcher_features_equal_the_studys_market_features():
    import signals
    import watch
    rng = np.random.default_rng(6)
    idx = pd.date_range("2026-01-01", periods=24 * 60, freq="1h", tz="UTC")
    close = 60000 * np.exp(np.cumsum(rng.normal(0, 0.004, len(idx))))
    candles = pd.DataFrame({"high": close * 1.002, "low": close * 0.998, "close": close, "volume": rng.lognormal(5, 0.3, len(idx)),
                            "quote": 1e6, "trades": 100, "taker_buy": 50.0}, index=idx)
    m = pd.DataFrame({"oi": rng.uniform(9, 11, len(idx)), "top_ls": 1.2, "all_ls": 1.5, "taker_ratio": 1.0}, index=idx)
    fund = pd.Series(0.0001, index=idx[::8])
    weeks = pd.date_range("2026-01-05", periods=8, freq="7D", tz="UTC")
    cot = pd.DataFrame({"public_from": weeks, "open_interest": 100.0,
                        **{f"{w}_{s}": 10.0 for w in ("asset_mgr", "lev_funds", "dealer") for s in ("long", "short")}})
    chain = pd.DataFrame({c: 1.0 for c in ("FlowInExNtv", "FlowOutExNtv", "SplyExNtv", "onchain_value_btc")},
                         index=pd.date_range("2026-01-01", periods=60, freq="1D", tz="UTC"))
    moves = pd.DataFrame({"time": [idx[500]], "net_btc": [-900.0], "internal": [False]})
    full, groups = signals.build(candles, m, fund, cot, chain, moves)
    pd.testing.assert_frame_equal(watch.market_features(candles, m, fund), full[groups["market"]])


def test_a_year_without_any_alert_is_printed_not_crashed():
    import detector
    line = detector.fold_line({"year": 2023, "alerts": 0, "precision": None, "base_rate": 0.2, "direction_accuracy": 0.5})
    assert "2023 alerts=0 right=- base=20%" in line


def test_unusual_means_unusual_against_the_past_only():
    import detector
    s = pd.Series(np.r_[np.ones(24 * 200), 100.0, np.ones(24 * 50), np.full(24 * 50, 1000.0)])
    high = detector.unusual(s, 0.95, high=True)
    i = 24 * 200
    assert high[i]  # 100 is extreme against what had been seen, even though far bigger values come later
    changed = s.copy()
    changed.iloc[i + 1:] = -5.0
    assert (detector.unusual(changed, 0.95, high=True)[: i + 1] == high[: i + 1]).all()


def test_an_outcome_waits_for_the_slowest_boom_window():
    import watch
    now = pd.Timestamp("2026-12-10 12:00", tz="UTC")
    log = pd.DataFrame({"hour_utc": [now - pd.Timedelta("5h"), now - pd.Timedelta("12h"), now - pd.Timedelta("8D")],
                        "boom_within_4h": np.nan})
    # 5 h ago: a 1 h candle boom starting in the 4th hour may not have reached its floor yet
    assert list(watch.due(log, now)) == [False, True, False]


def test_klines_are_paged_and_the_forming_candle_is_dropped():
    import watch
    row = lambda i: [i * 60_000, "1", "2", "0.5", "1.5", "10", 0, "15", 3, "5"]
    pages = iter([[row(i) for i in range(1000)], [row(i) for i in range(1000, 1003)]])
    d = watch.klines("1m", start=pd.Timestamp(0, tz="UTC"), get=lambda url: next(pages), pause=0)
    assert len(d) == 1002 and d.index[-1] == pd.Timestamp(1001 * 60, unit="s", tz="UTC")
