"""E2: what the Top-N as a whole is doing, counted only over coins with a known price."""
import json

from agents.A005_Market_Data_Intelligence import cli
from agents.A005_Market_Data_Intelligence.core.snapshot import build_snapshot
from agents.A005_Market_Data_Intelligence.core.state import MarketState


def _market(changes):
    """{symbol: (24 h change %, 1 min change %)} -> a state that has watched each for a minute."""
    m = MarketState()
    m.feed_state = "live"
    m.set_light(list(changes))
    for sym, (day, minute) in changes.items():
        if day is None:
            continue
        start = (100 + day) / (1 + minute / 100)
        for i in range(62):
            price = start if i < 61 else 100 + day
            m.light[sym].on_ticker({"c": str(price), "o": "100", "h": "200", "l": "1", "q": "1"}, i * 1000)
    return m


def test_overview_counts_only_known_prices():
    m = _market({"BTC/USDT": (2.0, 0.1), "ETH/USDT": (5.0, -0.2), "SOL/USDT": (-3.0, 0.0),
                 "XRP/USDT": (1.0, 0.3), "ZZZ/USDT": (None, 0)})
    o = build_snapshot(m, 61_500)["overview"]
    assert (o["coins"], o["priced"], o["up_1m"], o["down_1m"], o["flat_1m"]) == (5, 4, 2, 1, 1)
    assert o["median_change_24h_pct"] == 1.5 and o["btc_change_24h_pct"] == 2.0
    assert o["beating_btc_24h"] == 1  # ETH only
    assert [g["symbol"] for g in o["top_gainers_24h"]] == ["ETH/USDT", "BTC/USDT", "XRP/USDT"]
    assert [g["symbol"] for g in o["top_losers_24h"]] == ["SOL/USDT"]  # only coins that actually fell
    assert o["top_losers_24h"][0]["change_24h_pct"] == -3.0


def test_overview_with_nothing_known_makes_no_claim():
    o = build_snapshot(MarketState(), 1_000)["overview"]
    assert o["priced"] == 0 and o["median_change_24h_pct"] is None and o["beating_btc_24h"] is None
    assert o["top_gainers_24h"] == [] and o["top_losers_24h"] == []


def test_cli_snapshot_prints_all_three_tiers(monkeypatch, tmp_path, capsys):
    path = tmp_path / "live.json"
    path.write_text(json.dumps({
        "schema": 1, "as_of": "2020-01-01T00:00:00+00:00", "feed": {"state": "live", "since": "x", "symbols_live": 1},
        "symbols": {"BTC/USDT": {"price": 100.0, "spread_bps": 1.5, "stale_ms": 120}},
        "overview": {"coins": 50, "priced": 49, "up_1m": 30, "down_1m": 15, "flat_1m": 4},
        "futures": {"feed": {"market": "live", "public": "down"},
                    "symbols": {"BTC/USDT": {"full": True, "mark_price": 101.0, "funding_rate": 0.0001}}},
    }), encoding="utf-8")
    monkeypatch.setattr(cli, "SNAPSHOT_PATH", path)
    assert cli.main(["snapshot"]) == 0
    out = capsys.readouterr().out
    assert "priced 49/50" in out and "up 30" in out
    assert "market=live public=down" in out and "mark=101.0" in out
