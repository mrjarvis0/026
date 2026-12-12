"""The daily trend rules' state reaches the bus once per rule per day (a shared regime for every agent)."""
import json
from datetime import timedelta

import pytest

from bootstrap.consumers import librarian
from bootstrap.relays import t03_trend as relay
from bootstrap.wire import build_store


@pytest.fixture
def store(tmp_path):
    return build_store(tmp_path / "bus.db")


def state_file(tmp_path, day, asset="BTC", **long_by_rule):
    wallets = {f"{asset}:{name}": {"cash": 1000.0, "qty": 0.0, "day": day, "want": want, "price": 46000.0}
               for name, want in long_by_rule.items()}
    path = tmp_path / "state.json"
    path.write_text(json.dumps(wallets), encoding="utf-8")
    return path


def test_each_rule_is_published_once_per_day(store, tmp_path):
    day = store.now().date().isoformat()
    path = state_file(tmp_path, day, SMA50=False, MOM28=True, HOLD=True)
    first = relay.relay_once(store, state_path=path)
    assert (first.published, first.rejected) == (3, [])
    assert relay.relay_once(store, state_path=path).published == 0
    path = state_file(tmp_path, (store.now() + timedelta(days=1)).date().isoformat(), SMA50=True, MOM28=True, HOLD=True)
    assert relay.relay_once(store, state_path=path).published == 3          # a new day is new news


def test_the_regime_says_long_or_cash_with_the_price_it_saw(store, tmp_path):
    day = store.now().date().isoformat()
    relay.relay_once(store, state_path=state_file(tmp_path, day, SMA50=False))
    import sqlite3
    row = sqlite3.connect(store.db_path).execute("SELECT type, subject, envelope FROM events").fetchone()
    data = json.loads(row[2])["data"]
    assert row[:2] == ("t03.trend.regime", "rule:BTC:SMA50")
    assert data == {"asset": "BTC", "rule": "SMA50", "day": day, "long": False, "price": 46000.0}


def test_old_state_files_without_the_regime_field_are_ignored_and_a_missing_file_is_quiet(store, tmp_path):
    path = tmp_path / "state.json"
    path.write_text(json.dumps({"BTC:SMA50": {"cash": 1000.0, "qty": 0.0, "day": "2026-12-01"}}), encoding="utf-8")
    assert relay.relay_once(store, state_path=path).published == 0
    assert relay.relay_once(store, state_path=tmp_path / "nope.json").published == 0


def test_a_stale_tracker_is_reported_as_unhealthy(store, tmp_path):
    relay.relay_once(store, state_path=state_file(tmp_path, "2026-01-01", SMA50=True))
    assert store.health("T03:trend")["last_ok_at"] is None


def test_librarian_files_it_with_the_trading_records():
    assert librarian.namespace_for({"type": "t03.trend.regime"}) == "trading"
    assert "t03.*" in librarian.TYPES


def test_every_coin_is_published_under_its_own_subject(store, tmp_path):
    day = store.now().date().isoformat()
    wallets = {}
    for asset, long in (("BTC", True), ("ETH", False), ("SOL", True)):
        wallets.update(json.loads(state_file(tmp_path, day, asset=asset, SMA50=long).read_text(encoding="utf-8")))
    path = tmp_path / "all.json"
    path.write_text(json.dumps(wallets), encoding="utf-8")
    assert relay.relay_once(store, state_path=path).published == 3
    import sqlite3
    rows = sqlite3.connect(store.db_path).execute("SELECT subject FROM events ORDER BY subject").fetchall()
    assert [r[0] for r in rows] == ["rule:BTC:SMA50", "rule:ETH:SMA50", "rule:SOL:SMA50"]
