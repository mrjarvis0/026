import json
import sys
from pathlib import Path
from urllib.parse import unquote

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from agents.A009_Technical_Pattern_Intelligence.flow import collector, netflow, toptraders, universe  # noqa: E402
from agents.A009_Technical_Pattern_Intelligence.flow.http import Guard, get_json  # noqa: E402

FX = Path(__file__).parent / "fixtures"
load = lambda n: json.loads((FX / n).read_text(encoding="utf-8"))  # noqa: E731
HOUR = 3_600_000
NOW = 1_800_000_000.0 + 1800  # half past the hour: the newest candle is still forming
NOW_MS = int(NOW * 1000)


def rows(buy_share: float, quote: float = 1_000_000.0, n: int = 169):
    """Synthetic hourly klines in Binance's real row shape; the last row is the forming candle."""
    h = NOW_MS // HOUR
    return [[(h - 168 + i) * HOUR, "1", "1", "1", "1", "1", (h - 168 + i + 1) * HOUR - 1, str(quote), 10, "0", str(quote * buy_share), "0"] for i in range(n)]


def test_real_kline_row_parses_to_dollars():
    c = netflow.parse_klines(load("klines_btc.json"))[0]
    assert c.close_ms == 1797901199999
    assert c.quote == pytest.approx(39551930.2742653) and c.buy == pytest.approx(12112914.473424)


def test_garbled_kline_rows_are_refused():
    with pytest.raises(ValueError):
        netflow.parse_klines([[1, 2, 3]])


def test_net_taker_dollars_are_buys_minus_sells():
    assert netflow.net(netflow.Candle(0, 100.0, 60.0)) == 20.0
    assert netflow.net(netflow.Candle(0, 100.0, 25.0)) == -50.0


def test_regression_the_forming_candle_is_not_counted():
    cs = netflow.parse_klines(rows(0.6))
    f = netflow.window_flows(cs, NOW_MS)
    assert f["1h"]["quote"] == 1_000_000.0           # one closed hour, not the forming one as well
    assert f["24h"]["quote"] == 24_000_000.0
    assert f["7d"]["quote"] == 168_000_000.0 and f["7d"]["net"] == pytest.approx(168 * 200_000.0)


def test_a_window_without_enough_closed_candles_has_no_number():
    cs = netflow.parse_klines(rows(0.6)[-4:])       # 3 closed + 1 forming
    f = netflow.window_flows(cs, NOW_MS)
    assert f["1h"] is not None and f["4h"] is None and f["24h"] is None and f["7d"] is None


def test_spark_is_a_running_total_of_24_closed_hours():
    s = netflow.spark(netflow.parse_klines(rows(0.6)), NOW_MS)
    assert len(s) == 24 and s[0] == 200_000 and s[-1] == 24 * 200_000


def test_universe_drops_stablecoins_wrapped_gold_and_the_unranked_thin():
    coins, _ = universe.pick_universe(load("ticker24h.json"), None)
    assert {c["base"] for c in coins} == {"BTC", "ETH", "SOL", "DOGE"}


def test_universe_ranks_by_market_cap_and_puts_unranked_coins_after_by_volume():
    coins, how = universe.pick_universe(load("ticker24h.json"), load("coingecko_markets.json"))
    assert how == "market_cap"
    assert [c["base"] for c in coins][:2] == ["BTC", "ETH"] and [c["mcRank"] for c in coins][:2] == [1, 2]
    assert all(c["mcRank"] is None for c in coins[2:])
    assert [c["rank"] for c in coins] == [1, 2, 3, 4]


def test_a_coingecko_row_whose_price_does_not_match_is_not_used():
    cg = load("coingecko_markets.json")
    for c in cg:
        if c["symbol"] == "eth":
            c["current_price"] *= 10                  # a different coin that shares the ticker
    coins, _ = universe.pick_universe(load("ticker24h.json"), cg)
    assert next(c for c in coins if c["base"] == "ETH")["mcRank"] is None


def test_without_coingecko_the_rank_is_by_volume_and_says_so():
    coins, how = universe.pick_universe(load("ticker24h.json"), None)
    assert how == "volume"
    vols = [c["quoteVolume"] for c in coins]
    assert vols == sorted(vols, reverse=True) and all(c["mcRank"] is None for c in coins)


def test_universe_is_capped():
    assert len(universe.pick_universe(load("ticker24h.json"), None, n=2)[0]) == 2


def test_summary_bought_sold_and_tiers():
    mk = lambda rank, net, buy, quote: {"rank": rank, "flows": {w: {"net": net, "buy": buy, "quote": quote} for w in netflow.WINDOWS}}  # noqa: E731
    s = collector.summarise([mk(1, 100.0, 300.0, 500.0), mk(25, -40.0, 100.0, 240.0), mk(150, 10.0, 60.0, 110.0)])["24h"]
    assert (s["net"], s["bought"], s["sold"], s["coinsBought"], s["coinsSold"], s["coins"]) == (70, 110, -40, 2, 1, 3)
    assert s["buyShare"] == pytest.approx(460 / 850, abs=1e-4)
    t = s["tiers"]
    assert (t["top20"]["net"], t["r21_100"]["net"], t["r101_200"]["net"]) == (100, -40, 10)


def test_a_coin_without_a_window_is_left_out_of_that_window_only():
    ok = {"rank": 1, "flows": {w: {"net": 5.0, "buy": 5.0, "quote": 10.0} for w in netflow.WINDOWS}}
    new = {"rank": 2, "flows": {"1h": {"net": 1.0, "buy": 1.0, "quote": 2.0}, "4h": None, "24h": None, "7d": None}}
    s = collector.summarise([ok, new])
    assert s["1h"]["coins"] == 2 and s["24h"]["coins"] == 1


def test_top_trader_row_becomes_a_percentage_with_its_trend():
    t = toptraders.parse(load("top_position_ratio_btc.json"))
    assert t["longPct"] == pytest.approx(float(load("top_position_ratio_btc.json")[-1]["longAccount"]) * 100, abs=0.01)
    assert t["prevLongPct"] == pytest.approx(float(load("top_position_ratio_btc.json")[0]["longAccount"]) * 100, abs=0.01)
    assert toptraders.parse([]) is None and toptraders.parse([{"x": 1}]) is None


def test_top_trader_aggregate_needs_enough_coins_and_uses_only_the_top_20():
    coins = [{"rank": i, "longPct": 60.0} for i in range(1, 6)] + [{"rank": 50, "longPct": 10.0}]
    a = toptraders.aggregate(coins)
    assert a["longPct"] == 60.0 and a["coins"] == 5
    assert toptraders.aggregate(coins[:4])["longPct"] is None


def fake_get(fail=(), cg_down=False):
    calls = []

    def get(url, guard=None, **_):
        calls.append(url)
        if "ticker/24hr" in url:
            return load("ticker24h.json")
        if "coingecko" in url:
            if cg_down:
                raise OSError("coingecko down")
            return load("coingecko_markets.json")
        if "/api/v3/klines" in url:
            sym = unquote(url.split("symbol=")[1].split("&")[0])
            if sym in fail:
                raise OSError("boom")
            return rows({"BTCUSDT": 0.6, "ETHUSDT": 0.55, "DOGEUSDT": 0.4}.get(sym, 0.5))
        if "fapi/v1/ticker/price" in url:
            return load("fapi_price.json")
        if "topLongShortPositionRatio" in url:
            return [{"symbol": "X", "longAccount": "0.60", "shortAccount": "0.40", "longShortRatio": "1.5", "timestamp": NOW_MS - HOUR * (23 - i)} for i in range(24)]
        raise AssertionError("unexpected url " + url)
    get.calls = calls
    return get


def test_collect_writes_both_files_atomically_with_honest_metadata(tmp_path):
    g = fake_get()
    r = collector.collect(tmp_path, NOW, get=g, workers=2)
    d = tmp_path / "data" / "home"
    assert sorted(p.name for p in d.iterdir()) == ["flow.json", "toptraders.json"]  # no .tmp left behind
    f = json.loads((d / "flow.json").read_text())
    assert f["source"]["rank"] == "market_cap" and f["source"]["universe"] == 4 and f["source"]["failed"] == []
    assert f["windowEnd"].startswith("2027-01-15T08:00:00")  # the last finished hour, not the forming one
    assert f["windows"]["24h"]["coinsBought"] == 2 and f["windows"]["24h"]["coinsSold"] == 1  # BTC, ETH bought; DOGE sold; SOL flat
    btc = next(c for c in f["coins"] if c["symbol"] == "BTC")
    assert btc["net"]["24h"] == 24 * 200_000 and len(btc["spark"]) == 24 and btc["thin"] is False
    top = json.loads((d / "toptraders.json").read_text())
    assert top["proxy"] is True and top["validated"] is False
    assert {c["symbol"] for c in top["coins"]} == {"BTC", "ETH", "SOL", "DOGE"} and r["topTraders"] == 4  # only coins with a perpetual are asked


def test_one_failing_coin_is_listed_and_does_not_stop_the_run(tmp_path):
    r = collector.collect(tmp_path, NOW, get=fake_get(fail=("SOLUSDT",)), workers=2)
    f = json.loads((tmp_path / "data" / "home" / "flow.json").read_text())
    assert [x["symbol"] for x in f["source"]["failed"]] == ["SOL"] and r["flowFailed"] == 1
    assert "SOL" not in {c["symbol"] for c in f["coins"]}


def test_coingecko_down_falls_back_to_volume_rank_and_says_so(tmp_path):
    collector.collect(tmp_path, NOW, get=fake_get(cg_down=True), workers=2)
    assert json.loads((tmp_path / "data" / "home" / "flow.json").read_text())["source"]["rank"] == "volume"


def test_tickers_down_fails_the_run_and_leaves_the_old_files_alone(tmp_path):
    old = tmp_path / "data" / "home"
    old.mkdir(parents=True)
    (old / "flow.json").write_text('{"old": true}')
    def get(url, **_):
        raise OSError("no network")
    with pytest.raises(OSError):
        collector.collect(tmp_path, NOW, get=get)
    assert json.loads((old / "flow.json").read_text()) == {"old": True}


def test_get_json_retries_then_names_the_host():
    attempts = []
    class R:
        headers = {"x-mbx-used-weight-1m": "10"}
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b'{"ok": 1}'
    def opener(req, timeout):
        attempts.append(1)
        if len(attempts) < 3:
            raise OSError("timed out")
        return R()
    g = Guard()
    assert get_json("https://data-api.binance.vision/x", opener=opener, sleep=lambda s: None, guard=g) == {"ok": 1} and g.used == 10
    with pytest.raises(OSError, match="data-api.binance.vision"):
        get_json("https://data-api.binance.vision/x", opener=lambda *a, **k: (_ for _ in ()).throw(OSError("down")), sleep=lambda s: None, retries=1)


def test_the_weight_guard_waits_and_then_gives_up_when_binance_says_the_minute_is_busy():
    slept = []
    g = Guard(max_used=100, sleep=slept.append)
    g.used = 500
    assert g.wait(tries=2, pause=3.0) is True and slept == [3.0]  # after one pause the minute has rolled over
    g.used = 500
    g.note({"X-MBX-USED-WEIGHT-1M": "900"})
    assert g.used == 900


def test_regression_a_ticker_with_non_ascii_letters_is_url_encoded(tmp_path):
    tick = load("ticker24h.json") + [{"symbol": "\u725b\u6765USDT", "quoteVolume": "5000000", "lastPrice": "0.5"}]
    seen = []
    base = fake_get()
    def get(url, **kw):
        seen.append(url)
        return tick if "ticker/24hr" in url else base(url, **kw)
    collector.collect(tmp_path, NOW, get=get, workers=2)
    klines = [u for u in seen if "/klines" in u]
    assert any("%E7%89%9B%E6%9D%A5USDT" in u for u in klines) and all(u.isascii() for u in seen)
