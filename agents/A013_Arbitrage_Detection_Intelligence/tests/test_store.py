import pytest

from agents.A013_Arbitrage_Detection_Intelligence.core.store import Store
from agents.A013_Arbitrage_Detection_Intelligence.core.types import Lane, Route

R = Route("CKB", "gate", "kucoin")
R_REV = Route("CKB", "kucoin", "gate")
BOOKS = {"gate": {"bids": [[0.9, 10]], "asks": [[1.0, 10]], "at": 100.0},
         "kucoin": {"bids": [[1.1, 10]], "asks": [[1.2, 10]], "at": 100.0}}
HOUR = 3600.0


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "t.db")


def episode(store, route, opened, confirm_pnl):
    """An opened and confirmed episode; confirm_pnl None means the confirm book was too thin."""
    eid = store.open_episode(route, opened, BOOKS, 0.5)
    store.set_confirm(eid, opened + 2, BOOKS, confirm_pnl)
    return eid


def test_open_episode_survives_reopen(tmp_path):
    path = tmp_path / "t.db"
    eid = Store(path).open_episode(R, 100.0, BOOKS, 1.2)
    rows = Store(path).open_episodes()
    assert [r.id for r in rows] == [eid]
    assert rows[0].route == R and rows[0].signal_books == BOOKS
    assert rows[0].signal_pnl_usdt == 1.2 and rows[0].closed_at is None and rows[0].confirmed_at is None


def test_unconfirmed_respects_delay(store):
    eid = store.open_episode(R, 100.0, BOOKS, 1.2)
    assert store.unconfirmed(101.0, 2) == []
    assert [r.id for r in store.unconfirmed(102.0, 2)] == [eid]
    store.set_confirm(eid, 102.0, BOOKS, 0.4)
    assert store.unconfirmed(200.0, 2) == []
    row = store.episodes_since(0)[0]
    assert row.confirmed_at == 102.0 and row.confirm_pnl_usdt == 0.4 and row.confirm_books == BOOKS


def test_close_episode_and_last_closed_at(store):
    eid = store.open_episode(R, 100.0, BOOKS, 1.2)
    assert store.last_closed_at(R) is None
    store.close_episode(eid, 160.0)
    assert store.open_episodes() == []
    assert store.last_closed_at(R) == 160.0
    assert store.last_closed_at(Route("API3", "gate", "kucoin")) is None


def test_rejection_totals_sum_by_reason(store):
    store.add_rejections(10.0, {"different_contract": 2, "wallet_closed": 1})
    store.add_rejections(20.0, {"different_contract": 3})
    assert store.rejection_totals(0) == {"different_contract": 5, "wallet_closed": 1}
    assert store.rejection_totals(15.0) == {"different_contract": 3}


def test_coverage_roundtrip(store):
    store.add_coverage(10.0, ["gate", "kucoin"], ["htx"], 3)
    assert store.coverage_since(0) == [(10.0, ["gate", "kucoin"], ["htx"], 3)]


def test_top_lanes_sums_losses_and_needs_min_episodes(store):
    now = 100 * HOUR
    episode(store, R, now - 3 * HOUR, 1.0)
    episode(store, R_REV, now - 2 * HOUR, -0.4)          # reversed route lands in the same lane
    episode(store, R, now - 1 * HOUR, 0.2)
    other = Route("API3", "gate", "htx")
    episode(store, other, now - HOUR, 5.0)
    episode(store, other, now - 2 * HOUR, 5.0)           # only 2 episodes -> below the minimum
    lanes = store.top_lanes(now, 24, 3, 10)
    assert len(lanes) == 1
    assert (lanes[0].coin, lanes[0].a, lanes[0].b, lanes[0].episodes) == ("CKB", "gate", "kucoin", 3)
    assert lanes[0].pnl_usdt == pytest.approx(0.8)


def test_top_lanes_sorted_best_first_and_limited(store):
    now = 100 * HOUR
    for coin, pnl in (("AAA", 0.1), ("BBB", 0.9), ("CCC", 0.5)):
        for k in range(3):
            episode(store, Route(coin, "gate", "kucoin"), now - (k + 1) * HOUR, pnl)
    assert [lane.coin for lane in store.top_lanes(now, 24, 3, 10)] == ["BBB", "CCC", "AAA"]
    assert [lane.coin for lane in store.top_lanes(now, 24, 3, 2)] == ["BBB", "CCC"]


def test_top_lanes_respects_window(store):
    now = 100 * HOUR
    episode(store, R, now - 25 * HOUR, 1.0)
    episode(store, R, now - 1 * HOUR, 1.0)
    assert store.top_lanes(now, 24, 1, 10)[0].episodes == 1


def test_none_confirm_counts_zero_but_counts_as_episode(store):
    now = 100 * HOUR
    episode(store, R, now - 3 * HOUR, 1.0)
    episode(store, R, now - 2 * HOUR, None)
    episode(store, R, now - 1 * HOUR, 0.5)
    lane = store.top_lanes(now, 24, 3, 10)[0]
    assert lane.episodes == 3 and lane.pnl_usdt == pytest.approx(1.5)


def test_tracked_lanes_kept_7_days_and_capped(store):
    day = 24 * HOUR
    lane = Lane("CKB", "gate", "kucoin", 3, 0.8)
    store.touch_lanes([lane], 0.0)
    assert store.tracked_lanes(6.9 * day, 7, 30) == [lane]
    assert store.tracked_lanes(7.1 * day, 7, 30) == []
    for i in range(40):
        store.touch_lanes([Lane(f"C{i:02d}", "gate", "kucoin", 3, 0.1)], 100.0 + i)
    tracked = store.tracked_lanes(200.0, 7, 30)
    assert len(tracked) == 30 and tracked[0].coin == "C39"       # most recently touched first


def test_top_coins_by_hits(store):
    store.bump_coin_hits(["A", "B"], 1.0)
    store.bump_coin_hits(["A"], 2.0)
    assert store.top_coins(1) == ["A"]
    assert store.top_coins(5) == ["A", "B"]


def test_the_questions_of_every_cycle_never_read_the_whole_table(store):
    """2026-12-23: without these indexes the recorder read 137 GB of a 7 MB file in an hour (each row carries 6 KB of order books)."""
    plan = lambda sql, *args: " ".join(r[3] for r in store._db.execute("EXPLAIN QUERY PLAN " + sql, args))  # noqa: E731
    assert "ix_episodes_route" in plan("SELECT MAX(closed_at) FROM episodes WHERE coin=? AND buy=? AND sell=?", "a", "b", "c")
    assert "ix_episodes_unconfirmed" in plan("SELECT id, signal_books FROM episodes WHERE confirmed_at IS NULL AND opened_at <= ? ORDER BY id", 1.0)
    assert "ix_episodes_open" in plan("SELECT id, signal_books FROM episodes WHERE closed_at IS NULL ORDER BY id")
    assert "COVERING INDEX ix_episodes_lane" in plan("SELECT coin, MIN(buy, sell) AS a, MAX(buy, sell) AS b, COUNT(*), SUM(COALESCE(confirm_pnl_usdt, 0)) AS pnl "
                                                     "FROM episodes WHERE opened_at >= ? GROUP BY coin, a, b", 1.0)
