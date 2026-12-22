"""Run: python -m pytest research/alpha_arena/test_study.py -q"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from study import round_trips


def fill(side, sz, px, start, t, pnl=0.0, coin="BTC"):
    return {"coin": coin, "side": side, "sz": str(sz), "px": str(px), "startPosition": str(start),
            "time": t * 60_000, "closedPnl": str(pnl), "fee": "1", "tid": t}


def test_a_long_that_adds_while_losing_is_one_trade_and_is_marked():
    trips = round_trips([fill("B", 1, 100, 0, 0), fill("B", 1, 90, 1, 5), fill("A", 2, 80, 2, 20, pnl=-30)])
    (t,) = trips
    assert (t["side"], t["minutes"], t["pnl"], t["fees"], t["added_to_loser"]) == ("long", 20, -30, 3, True)


def test_adding_to_a_winning_short_is_not_marked_and_a_half_close_is_not_the_end():
    trips = round_trips([fill("A", 1, 100, 0, 0), fill("A", 1, 90, -1, 1), fill("B", 1, 85, -2, 2, pnl=10),
                         fill("B", 1, 80, -1, 3, pnl=15)])
    (t,) = trips
    assert (t["side"], t["pnl"], t["added_to_loser"]) == ("short", 25, False)


def test_a_position_opened_before_the_window_is_left_out():
    assert round_trips([fill("A", 1, 100, 1, 0, pnl=5)]) == []
