import pytest

from agents.A013_Arbitrage_Detection_Intelligence.core.episodes import EpisodeTracker
from agents.A013_Arbitrage_Detection_Intelligence.core.store import Store
from agents.A013_Arbitrage_Detection_Intelligence.core.types import Route

R = Route("CKB", "gate", "kucoin")
OTHER = Route("API3", "gate", "kucoin")


@pytest.fixture
def parts(tmp_path):
    store = Store(tmp_path / "t.db")
    return store, EpisodeTracker(store, rearm_s=60, recheck_s=10, stale_s=600)


def open_now(store, tracker, route, now):
    eid = store.open_episode(route, now, {}, 0.5)
    tracker.opened(route, eid)
    return eid


def test_gap_lasting_100_cycles_opens_once(parts):
    store, tracker = parts
    opened = 0
    for i in range(100):
        now = i * 3.0
        screen = {R: 0.5}
        for route in tracker.eligible(now, screen, 0.3):
            open_now(store, tracker, route, now)
            opened += 1
        tracker.sweep(now, screen)
    assert opened == 1 and len(store.episodes_since(0)) == 1


def test_only_routes_at_or_above_threshold_are_eligible(parts):
    _, tracker = parts
    assert tracker.eligible(0, {R: 0.29, OTHER: 0.31}, 0.3) == [OTHER]


def test_closes_below_fees_then_rearms_after_cooldown(parts):
    store, tracker = parts
    eid = open_now(store, tracker, R, 0.0)
    assert tracker.sweep(10.0, {R: -0.1}) == [eid]
    assert store.open_episodes() == [] and store.last_closed_at(R) == 10.0
    assert tracker.eligible(30.0, {R: 0.5}, 0.3) == []
    assert tracker.eligible(69.0, {R: 0.5}, 0.3) == []
    assert tracker.eligible(71.0, {R: 0.5}, 0.3) == [R]


def test_between_zero_and_threshold_keeps_open(parts):
    store, tracker = parts
    open_now(store, tracker, R, 0.0)
    assert tracker.sweep(10.0, {R: 0.1}) == []
    assert len(store.open_episodes()) == 1


def test_restart_does_not_duplicate(tmp_path):
    path = tmp_path / "t.db"
    store = Store(path)
    open_now(store, EpisodeTracker(store, 60, 10), R, 0.0)
    restarted = EpisodeTracker(Store(path), 60, 10)
    assert restarted.eligible(5.0, {R: 0.5}, 0.3) == []


def test_mark_checked_blocks_refetch(parts):
    _, tracker = parts
    tracker.mark_checked(R, 0.0)
    assert tracker.eligible(5.0, {R: 0.5}, 0.3) == []
    assert tracker.eligible(10.0, {R: 0.5}, 0.3) == [R]


def test_unseen_route_closed_after_stale_s(parts):
    store, tracker = parts
    eid = open_now(store, tracker, R, 0.0)
    assert tracker.sweep(0.0, {R: 0.5}) == []
    assert tracker.sweep(500.0, {}) == []
    assert tracker.sweep(601.0, {}) == [eid]
    assert store.open_episodes() == []
