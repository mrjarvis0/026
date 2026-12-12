"""One assessment per asset from everything the agents published (design 2026-12-10, AGENTS.md section 4)."""
from datetime import datetime, timedelta, timezone

import pytest

from orchestrator.core.fusion import HEALTH, fuse

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


def ago(**kw):
    return (NOW - timedelta(**kw)).isoformat()


def event(n, type_, subject, data, *, observed=None, source=None, maturity="implemented"):
    return {"event_id": f"evt_{n:016x}", "type": type_, "source": source or type_.split(".")[0].upper(),
            "subject": subject, "observed_at": observed or ago(minutes=10), "data": data,
            "detector": {"maturity": maturity} if maturity else None}


def regime(n, rule, long, day="2026-12-09", asset="BTC"):
    return event(n, "t03.trend.regime", f"rule:{asset}:{rule}",
                 {"asset": asset, "rule": rule, "day": day, "long": long, "price": 48000.0})


def healthy(**override):
    h = {name: {"ok": True, "last_ok_at": ago(minutes=1)} for name in HEALTH.values()}
    h.update(override)
    return h


UP = [regime(1, "SMA50", True), regime(2, "MOM28", True)]


def test_trend_up_and_no_veto_allows_new_entries():
    a = fuse("BTC", UP, {}, healthy(), NOW)
    assert (a["regime"], a["new_entries"]) == ("up", "allow")
    assert a["vetoes"] == [] and a["conflicts"] == [] and a["confidence"] is None


def test_trend_down_holds():
    a = fuse("BTC", [regime(1, "SMA50", False), regime(2, "MOM28", False)], {}, healthy(), NOW)
    assert (a["regime"], a["new_entries"]) == ("down", "hold") and "cash" in a["reasons"][0]


@pytest.mark.parametrize("events", [[], [regime(1, "SMA50", True, day="2026-12-01")]])
def test_unknown_regime_is_not_permission(events):
    a = fuse("BTC", events, {}, healthy(), NOW)
    assert (a["regime"], a["new_entries"]) == ("unknown", "hold")


def test_the_newest_verdict_of_a_rule_wins():
    old = regime(1, "SMA50", True, day="2026-12-08")
    new = regime(2, "SMA50", False, day="2026-12-09")
    assert fuse("BTC", [new, old], {}, healthy(), NOW)["regime"] == "down"


def test_a_pause_flag_vetoes_even_in_an_uptrend():
    flags = {"market:binance:BTC/USDT": {"reason": "news (hack, 3 sources)", "event_id": "evt_x", "expires_at": None}}
    a = fuse("BTC", UP, flags, healthy(), NOW)
    assert a["new_entries"] == "hold" and a["vetoes"] == [{"by": "pause_flag", "reason": "news (hack, 3 sources)", "event_id": "evt_x"}]
    assert fuse("ETH", UP, flags, healthy(), NOW)["vetoes"] == []      # another asset is not affected


def test_disagreeing_rules_are_recorded_not_resolved():
    a = fuse("BTC", [regime(1, "SMA50", True), regime(2, "MOM28", False)], {}, healthy(), NOW)
    assert a["new_entries"] == "allow"                                  # SMA50 decides, by design
    [c] = a["conflicts"]
    assert c["between"] == ["T03:SMA50", "T03:MOM28"] and "evt_0000000000000001" in c["event_ids"]
    assert len(a["says"]["T03"]) == 2                                   # both sides kept


def test_every_statement_keeps_its_own_provenance_and_age():
    news = event(3, "a002.news.narrative", "asset:BTC",
                 {"asset": "BTC", "claim": "Big fund buys", "category": "general", "source_count": 2,
                  "epistemic_status": "likely_true", "confidence": 0.7, "last_seen": ago(hours=2)}, observed=ago(hours=2))
    burst = event(4, "a005.market.volume_burst", "market:binance:BTC/USDT", {"symbol": "BTC/USDT"})
    a = fuse("BTC", UP + [news, burst], {}, healthy(), NOW)
    [n] = a["says"]["A002"]
    assert (n["event_id"], n["age_h"], n["maturity"]) == (news["event_id"], 2.0, "implemented")
    assert "Big fund buys" in n["summary"] and a["says"]["A005"][0]["summary"].startswith("volume_burst")
    assert a["new_entries"] == "allow"                                  # context never changes the decision


def test_other_assets_and_old_events_are_left_out():
    sol = event(3, "a002.news.narrative", "asset:SOL", {"asset": "SOL", "claim": "x", "category": "general",
                                                        "source_count": 1, "last_seen": ago(hours=1)})
    old = event(4, "a005.market.volume_burst", "market:binance:BTC/USDT", {}, observed=ago(days=3))
    eth_burst = event(5, "a005.market.volume_burst", "market:binance:ETH/USDT", {})
    a = fuse("BTC", UP + [sol, old, eth_burst], {}, healthy(), NOW)
    assert "A002" not in a["says"] and "A005" not in a["says"]


def test_ethereum_chain_flows_belong_to_eth_and_btc_says_it_has_no_chain_data():
    flow = event(3, "a001.chain.exchange_flow", "chain:ethereum:Binance",
                 {"chain": "ethereum", "entity": "Binance", "hour_start": ago(hours=2), "net_native": -250.0,
                  "inflow_count": 3, "outflow_count": 40}, maturity=None)
    eth = fuse("ETH", [flow], {}, healthy(), NOW)
    assert "A001" in eth["says"] and "-250" in eth["says"]["A001"][0]["summary"]
    btc = fuse("BTC", UP + [flow], {}, healthy(), NOW)
    assert "A001" not in btc["says"] and any("no Bitcoin chain data" in g for g in btc["gaps"])
    assert eth["regime"] == "unknown"                                   # no ETH trend verdict in this test


def test_a_silent_or_stale_agent_is_a_named_gap_not_silence():
    h = healthy(**{HEALTH["A005"]: {"ok": True, "last_ok_at": ago(hours=2)},
                   HEALTH["A002"]: {"ok": False, "last_ok_at": ago(minutes=1)}})
    del h[HEALTH["A003"]]
    a = fuse("BTC", UP, {}, h, NOW)
    text = " | ".join(a["gaps"])
    assert "A005" in text and "A002" in text and "A003" in text and "A015" not in text


def test_many_events_are_capped_newest_first():
    burst = [event(10 + i, "a005.market.volume_burst", "market:binance:BTC/USDT", {}, observed=ago(minutes=i + 1))
             for i in range(20)]
    said = fuse("BTC", UP + burst, {}, healthy(), NOW)["says"]["A005"]
    assert len(said) == 5 and said[0]["event_id"] == burst[0]["event_id"]


def test_a_broken_event_is_skipped_and_reported():
    bad = {"event_id": "evt_bad", "type": "t03.trend.regime", "observed_at": "not-a-date", "data": {}}
    a = fuse("BTC", UP + [bad], {}, healthy(), NOW)
    assert a["new_entries"] == "allow" and any("evt_bad" in g for g in a["gaps"])


def test_each_asset_uses_its_own_trend_verdict():
    events = [regime(1, "SMA50", True, asset="BTC"), regime(2, "SMA50", False, asset="ETH"),
              regime(3, "SMA50", True, asset="SOL")]
    assert fuse("BTC", events, {}, healthy(), NOW)["new_entries"] == "allow"
    assert fuse("ETH", events, {}, healthy(), NOW)["regime"] == "down"
    assert fuse("SOL", events, {}, healthy(), NOW)["new_entries"] == "allow"


def test_a_verdict_published_before_assets_were_split_counts_as_bitcoin():
    old = event(1, "t03.trend.regime", "rule:SMA50", {"rule": "SMA50", "day": "2026-12-09", "long": True,
                                                      "price": 48000.0})
    assert fuse("BTC", [old], {}, healthy(), NOW)["regime"] == "up"
    assert fuse("ETH", [old], {}, healthy(), NOW)["regime"] == "unknown"
