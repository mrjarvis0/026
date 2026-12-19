import json

import pytest

from agents.A013_Arbitrage_Detection_Intelligence.core import config, cycle
from agents.A013_Arbitrage_Detection_Intelligence.core.lock import acquire_lock
from agents.A013_Arbitrage_Detection_Intelligence.core.store import Store
from agents.A013_Arbitrage_Detection_Intelligence.core.types import Quote, Route
from agents.A013_Arbitrage_Detection_Intelligence.tests.fakes import FakeMarket, gap_market

CKB = Route("CKB", "gate", "kucoin")
GAIN = pytest.approx(0.899, abs=1e-3)       # $50 bought at 1.00, sold at 1.02, 0.1 % fee each side


def engine_for(market):
    return cycle.make_engine(market, Store(config.DB_PATH), config.load())


def run(engine, market, start, n, step=3.0):
    stats = None
    for i in range(n):
        market.now = start + i * step
        stats = cycle.run_cycle(engine, market.now)
    return stats


def test_gap_for_100_cycles_one_confirmed_episode():
    market = gap_market()
    engine = engine_for(market)
    run(engine, market, 1000.0, 100)
    rows = engine.store.episodes_since(0)
    assert len(rows) == 1 and rows[0].route == CKB
    assert rows[0].signal_pnl_usdt == GAIN and rows[0].confirm_pnl_usdt == GAIN
    assert rows[0].confirmed_at == 1003.0


def test_restart_mid_gap_one_episode():
    market = gap_market()
    run(engine_for(market), market, 1000.0, 50)
    restarted = engine_for(market)
    run(restarted, market, 1150.0, 50)
    assert len(restarted.store.episodes_since(0)) == 1


def test_confirm_worse_than_signal_is_booked_as_loss():
    market = gap_market()
    engine = engine_for(market)
    run(engine, market, 1000.0, 1)
    market.books[("kucoin", "CKB/USDT")] = {"bids": [[0.95, 1000]], "asks": [[1.0, 1000]]}
    run(engine, market, 1003.0, 1)
    row = engine.store.episodes_since(0)[0]
    assert row.signal_pnl_usdt > 0 and row.confirm_pnl_usdt < 0


def test_unverified_exchange_counted_once_per_gap_and_no_book_fetch():
    market = FakeMarket()
    market.quotes = {"binance": {"CKB/USDT": Quote(0.99, 1.0, 1e6)}, "kucoin": {"CKB/USDT": Quote(1.02, 1.03, 1e6)}}
    engine = engine_for(market)
    run(engine, market, 1000.0, 5)
    assert engine.store.rejection_totals(0) == {"unverified": 1}
    assert engine.store.episodes_since(0) == []
    assert not any(ex == "binance" for ex, _ in market.book_calls)


def test_different_contract_counted_and_no_book_fetch():
    market = gap_market(("AI",), contracts={"AI": ("0xaaaa", "0xbbbb")})
    engine = engine_for(market)
    run(engine, market, 1000.0, 5)
    assert engine.store.rejection_totals(0) == {"different_contract": 1}
    assert market.book_calls == []


def test_coin_without_wallet_entry_never_fetches_books():
    market = gap_market()
    del market.wallet_data["gate"]["CKB"], market.wallet_data["kucoin"]["CKB"]
    engine = engine_for(market)
    run(engine, market, 1000.0, 5)
    assert engine.store.rejection_totals(0) == {"no_wallet_data": 1}
    assert market.book_calls == []


def test_book_below_threshold_counted_once_and_not_hammered():
    market = gap_market()
    market.books[("kucoin", "CKB/USDT")] = {"bids": [[1.0005, 1000]], "asks": [[1.03, 1000]]}   # tickers lie
    engine = engine_for(market)
    run(engine, market, 1000.0, 12)                      # 33 s with a 10 s recheck
    assert engine.store.rejection_totals(0) == {"book_below_threshold": 1}
    assert len(market.book_calls) <= 10                  # ~4 checks x 2 books, never one per cycle (24)
    assert engine.store.episodes_since(0) == []


@pytest.mark.parametrize("later, episodes", [(700.0, 1), (3700.0, 0)])
def test_failed_wallet_refresh_keeps_old_for_1h_then_unverified(later, episodes):
    market = gap_market()
    market.quotes["kucoin"]["CKB/USDT"] = Quote(0.99, 1.0, 1e6)         # no gap yet
    engine = engine_for(market)
    run(engine, market, 0.0, 1)                                          # wallets loaded at t=0
    market.wallets_fail = {"gate", "kucoin"}
    market.quotes["kucoin"]["CKB/USDT"] = Quote(1.02, 1.03, 1e6)        # gap appears, wallet refresh fails
    run(engine, market, later, 1)
    assert len(engine.store.episodes_since(0)) == episodes
    if not episodes:
        assert engine.store.rejection_totals(0) == {"no_wallet_data": 1}


def test_confirm_after_restart_records_real_time():
    market = gap_market()
    run(engine_for(market), market, 0.0, 1)                              # opened, not yet confirmed
    restarted = engine_for(market)
    run(restarted, market, 40.0, 1)
    row = restarted.store.episodes_since(0)[0]
    assert row.confirmed_at == 40.0 and row.confirm_pnl_usdt == GAIN


def test_confirm_too_late_is_recorded_unmeasured_without_fetching():
    market = gap_market()
    run(engine_for(market), market, 0.0, 1)
    calls = len(market.book_calls)
    restarted = engine_for(market)
    run(restarted, market, 1000.0, 1)
    row = restarted.store.episodes_since(0)[0]
    assert row.confirmed_at == 1000.0 and row.confirm_pnl_usdt is None and row.confirm_books is None
    assert len(market.book_calls) == calls


def test_vanished_books_record_none_not_a_crash():
    market = gap_market()
    engine = engine_for(market)
    run(engine, market, 1000.0, 1)
    market.book_error = True
    run(engine, market, 1003.0, 1)
    row = engine.store.episodes_since(0)[0]
    assert row.confirmed_at == 1003.0 and row.confirm_pnl_usdt is None


def test_exchange_down_recorded_in_coverage():
    market = gap_market()
    market.failed = ["gate"]
    engine = engine_for(market)
    run(engine, market, 1000.0, 1)
    assert engine.store.coverage_since(0) == [(1000.0, ["kucoin"], ["gate"], 0)]


def test_candidate_cap_counts_skipped():
    market = gap_market(tuple(f"C{i:02d}" for i in range(30)))
    engine = engine_for(market)
    stats = run(engine, market, 1000.0, 1)
    assert stats.skipped == 10 and stats.opened == 20
    assert engine.store.coverage_since(0)[0][3] == 10


def test_live_json_lists_tracked_lane_with_books_and_leaves_no_tmp():
    now = 100 * 3600.0
    market = gap_market()
    store = Store(config.DB_PATH)
    for hours_ago, pnl in ((3, 1.0), (2, -0.4), (1, 0.2)):               # a lane with 3 episodes in 24 h
        eid = store.open_episode(CKB, now - hours_ago * 3600, {}, 0.5)
        store.set_confirm(eid, now - hours_ago * 3600 + 2, {}, pnl)
    engine = cycle.make_engine(market, store, config.load())
    run(engine, market, now, 1)
    live = json.loads(config.LIVE_PATH.read_text(encoding="utf-8"))
    assert live["as_of"] == now and live["cycle"] == 1
    assert live["exchanges"]["gate"] == {"ok": True}
    lane = live["lanes"][0]
    assert (lane["coin"], lane["a"], lane["b"], lane["episodes"]) == ("CKB", "gate", "kucoin", 3)
    assert set(lane["books"]) == {"gate", "kucoin"} and lane["books"]["gate"]["asks"] == [[1.0, 1000]]
    assert lane["books_at"] == now
    assert lane["quotes"]["gate"] == [0.99, 1.0]
    assert lane["wallets"]["kucoin"]["ERC20"]["contract"] == f"0x{1:040x}"
    assert list(config.LIVE_PATH.parent.glob("*.tmp")) == []


def test_second_lock_refused(tmp_path):
    first = acquire_lock(tmp_path / "x.lock")
    assert first is not None
    assert acquire_lock(tmp_path / "x.lock") is None
    first.close()
    assert acquire_lock(tmp_path / "x.lock") is not None
