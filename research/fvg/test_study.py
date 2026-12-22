import numpy as np
import study


def test_fake_zone_keeps_distance_and_size_in_atr():
    assert study.fake_zone(1, dist=2.0, size=0.5, close=100.0, atr=4.0) == (92.0, 90.0)    # (top, bottom) below price
    assert study.fake_zone(-1, dist=2.0, size=0.5, close=100.0, atr=4.0) == (110.0, 108.0)  # above price
    assert study.fake_zone(1, dist=1.0, size=0.0, close=100.0, atr=4.0) == (96.0, 96.0)     # a level has no size


def test_matched_picks_candles_with_the_closest_move():
    moves = np.linspace(-5, 5, 2001)  # sorted
    picks = study.matched(moves, 3.0, np.random.default_rng(26))
    assert len(set(picks)) == study.N_FAKE
    assert all(abs(moves[i] - 3.0) <= 0.51 for i in picks)  # the 200 closest of a 0.005 grid span 3.0 +/- 0.5


def test_a_difference_counts_only_if_big_and_consistent():
    assert study.different(4.0, [1.0] * 11 + [-1.0] * 3, 3.0, 5.0)
    assert not study.different(2.9, [1.0] * 14, 3.0, 3.0)          # too small
    assert not study.different(4.0, [1.0] * 10 + [-1.0] * 4, 3.0, 3.0)  # too few coins
    assert not study.different(4.0, [1.0] * 14, 9.0, -1.0)         # years disagree
    assert study.different(-4.0, [-1.0] * 14, -3.0, -5.0)          # worse than fake is also a difference


def test_summary_can_be_written_as_json():
    import json
    import pandas as pd
    rows = [{"tf": "1h", "coin": "BTC", "kind": "level", "metric": "went", "real": r, "year": y, "trend": 1, "fib": 0, "sum": 5 + r, "count": 10}
            for r in (0, 1) for y in (1, 2)]
    json.dumps(study.summarise(pd.DataFrame(rows)))
