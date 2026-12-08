"""A002 news and A001 exchange flows reach the bus, the brain and (serious news only) T01's pause flags.

Found 2026-12-08: neither agent published anything, so no news or chain signal reached the trader.
"""
import json
import sqlite3
from datetime import timedelta

import pytest

from bootstrap import risk_flags
from bootstrap.consumers import librarian, risk_flagger
from bootstrap.relays import a001 as relay_a001
from bootstrap.relays import a002 as relay_a002
from bootstrap.wire import build_store

HACK = "Exchange wallet drained in confirmed exploit"


def news_db(path, now, **over):
    row = dict(id="n1", claim_text=HACK, status="spreading", last_seen=now.isoformat(), source_count=3,
               fomo_score=10.0, entities=json.dumps(["BTC", "TSLA"]), epistemic_status="likely_true",
               confidence=0.8, coordination_score=5.0, category="hack")
    row.update(over)
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE IF NOT EXISTS narratives (" + ",".join(row) + ")")
    con.execute("CREATE TABLE IF NOT EXISTS entities (symbol, entity_type)")
    con.execute("INSERT INTO entities VALUES ('BTC','crypto')")
    con.execute("INSERT INTO entities VALUES ('TSLA','stock')")
    con.execute(f"INSERT INTO narratives VALUES ({','.join('?' * len(row))})", list(row.values()))
    con.commit()
    con.close()
    return path


def flow_db(path, hour, rolled):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE exchange_flow_hourly (chain, hour_start, entity, inflow_count, inflow_value,"
                " outflow_count, outflow_value, blocks, complete_blocks, rolled_at)")
    big, tiny = str(5 * 10 ** 18).zfill(78), str(2 * 10 ** 18).zfill(78)
    con.execute("INSERT INTO exchange_flow_hourly VALUES ('ethereum',?,?,?,?,?,?,?,?,?)",
                (hour, "Binance", 40, big, 60, tiny, 300, 300, rolled))
    con.execute("INSERT INTO exchange_flow_hourly VALUES ('ethereum',?,?,?,?,?,?,?,?,?)",
                (hour, "TinyShop", 1, tiny, 0, "0", 300, 300, rolled))
    con.commit()
    con.close()
    return path


@pytest.fixture
def store(tmp_path):
    return build_store(tmp_path / "bus.db")


def events(store, prefix):
    con = sqlite3.connect(store.db_path)
    rows = con.execute("SELECT type, subject FROM events WHERE type LIKE ?", (prefix + "%",)).fetchall()
    con.close()
    return rows


def test_news_about_a_coin_is_published_once_and_stocks_are_not(store, tmp_path):
    db = news_db(tmp_path / "a002.db", store.now())
    first = relay_a002.relay_once(store, db_path=db)
    assert (first.published, first.rejected) == (1, [])
    assert events(store, "a002.") == [("a002.news.narrative", "asset:BTC")]
    assert relay_a002.relay_once(store, db_path=db).published == 0


def test_serious_confirmed_news_pauses_new_entries_for_that_coin(store, tmp_path):
    flags = tmp_path / "flags.json"
    relay_a002.relay_once(store, db_path=news_db(tmp_path / "a002.db", store.now()))
    risk_flagger.run_once(store, flags)
    flag = risk_flags.load_flags(flags)["market:binance:BTC/USDT"]
    assert flag["reason"].startswith("news (hack, 3 sources)") and flag["expires_at"]


@pytest.mark.parametrize("weak", [dict(source_count=1), dict(confidence=0.6), dict(category="general"),
                                  dict(epistemic_status="unconfirmed"), dict(epistemic_status="likely_false")])
def test_weak_news_is_recorded_but_pauses_nothing(store, tmp_path, weak):
    flags = tmp_path / "flags.json"
    relay_a002.relay_once(store, db_path=news_db(tmp_path / "a002.db", store.now(), **weak))
    risk_flagger.run_once(store, flags)
    assert risk_flags.load_flags(flags) == {} and len(events(store, "a002.")) == 1


def test_old_news_pauses_nothing(store, tmp_path):
    flags = tmp_path / "flags.json"
    old = news_db(tmp_path / "a002.db", store.now() - timedelta(hours=30))
    relay_a002.relay_once(store, db_path=old)
    risk_flagger.run_once(store, flags)
    assert risk_flags.load_flags(flags) == {}


def test_big_exchange_flows_are_published_and_stale_chain_data_is_not_called_healthy(store, tmp_path):
    db = flow_db(tmp_path / "a001.db", "2026-08-10T09:00:00+00:00", "2026-12-08T10:00:00+00:00")
    result = relay_a001.relay_once(store, db_path=db)
    assert (result.published, result.rejected) == (1, [])
    assert events(store, "a001.") == [("a001.chain.exchange_flow", "chain:ethereum:Binance")]
    assert store.health("A001:chain")["last_ok_at"] is None


def test_librarian_files_news_and_chain_in_their_own_namespaces():
    assert librarian.namespace_for({"type": "a002.news.narrative"}) == "news"
    assert librarian.namespace_for({"type": "a001.chain.exchange_flow"}) == "chain"
    assert {"a001.*", "a002.*"} <= set(librarian.TYPES)


def test_a_missing_database_is_quiet(store, tmp_path):
    for relay in (relay_a001, relay_a002):
        result = relay.relay_once(store, db_path=tmp_path / "nope.db")
        assert (result.published, result.rejected) == (0, [])
