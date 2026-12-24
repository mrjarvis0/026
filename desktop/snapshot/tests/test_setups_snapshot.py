import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from snapshot import journal, setups  # noqa: E402

NOW = 20_000 * 86400 + 12 * 3600  # noon of day 20,000


def _root(tmp_path, market):
    d = tmp_path / "research" / "setups"
    d.mkdir(parents=True)
    (d / f"results_{market}.json").write_text((ROOT / "research" / "setups" / f"results_{market}.json").read_text())
    return tmp_path


def test_only_finished_days_count():
    rows = [((20_000 - i) * 86400, 100.0 + i) for i in range(3)]
    assert sorted(setups.finished("crypto", "ETH/USDT", rows, NOW)) == [19_998, 19_999]
    assert 20_000 in setups.finished("stock", "TCS.NS", rows, NOW) and 20_000 not in setups.finished("stock", "AAPL", rows, NOW)  # Mumbai is closed at noon UTC, New York is not
    assert sorted(setups.finished("fx", "EUR/USD", [(19_998 * 86400 + 23 * 3600, 1.1), (19_999 * 86400, None)], NOW)) == [19_999]  # opened at 23:00: it is the next day


def test_an_empty_last_close_is_filled_from_the_same_day_only():
    days = {"timestamp": [100 * 86400, 101 * 86400], "close": [5.0, None]}
    assert setups.with_last(days, {"timestamp": [101 * 86400 + 60, 101 * 86400 + 120], "close": [6.0, None]})[-1] == (101 * 86400, 6.0)
    assert setups.with_last(days, {"timestamp": [100 * 86400 + 60], "close": [6.0]})[-1] == (101 * 86400, None)
    assert setups.with_last(days, None)[-1][1] is None


def test_a_match_is_listed_with_its_measured_past_and_a_dead_coin_is_not_a_match(tmp_path):
    up = {d: 100.0 + (d % 3) for d in range(19_900, 20_000)}
    up[19_999] = 150.0
    dead = {d - 30: c for d, c in up.items()}
    calls = []

    def fetch(root, market, now):
        calls.append(market)
        return {"UP/USDT": up, "DEAD/USDT": dead}, ["NEW/USDT"]
    root = _root(tmp_path, "crypto")
    out = setups.snapshot(root, "crypto", NOW, fetch)
    hit = next(r for r in out["rows"] if r["rule"] == "breakout")
    assert hit["symbols"] == ["UP/USDT"] and hit["up"] and [p["ahead"] for p in hit["past"]] == ["1d", "7d"]
    assert out["stopped"] == ["DEAD/USDT"] and out["missing"] == ["NEW/USDT"] and out["scanned"] == 1
    assert out["measured"]["passed"] == 0 and out["measured"]["symbols"] == 171
    setups.snapshot(root, "crypto", NOW + 60, fetch)
    assert calls == ["crypto"]  # the second look comes from the saved copy
    with pytest.raises(RuntimeError):
        setups.snapshot(_root(tmp_path / "x", "fx"), "fx", NOW, lambda *a: ({}, []))


def test_journal_takes_stocks_and_currencies_and_refuses_the_wrong_shape(tmp_path):
    t = {"style": "swing", "side": "long", "signal": "My own idea"}
    for market, name, bad in (("stock", "TCS.NS", "TC S"), ("forex", "EUR/USD", "EURUSD"), ("spot", "ETH/USDT", "ETH")):
        assert journal.add(tmp_path, {**t, "market": market, "coin": name}) > 0
        with pytest.raises(ValueError, match="must look like"):
            journal.add(tmp_path, {**t, "market": market, "coin": bad})
    assert json.dumps([r["coin"] for r in journal.rows(tmp_path)]) == '["ETH/USDT", "EUR/USD", "TCS.NS"]'
