"""Who announced a delisting first, and by how many days. No network."""
from datetime import datetime, timedelta, timezone

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import followers
from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import history

T0 = datetime(2026, 3, 1, tzinfo=timezone.utc)


def item(exchange, title, days, ident=None):
    return {"exchange": exchange, "kind": "delisting", "id": ident or f"{exchange}-{title}-{days}", "title": title,
            "url": "u", "announced_at": (T0 + timedelta(days=days)).isoformat(), "body": "", "code": None}


def test_first_announcement_per_asset_and_exchange_tokens_only():
    items = [item("binance", "Binance Will Delist AAA, BBB on 2026-04-01", 0),
             item("binance", "Binance Will Delist AAA on 2026-05-01", 30),                 # a later repeat: ignored
             item("okx", "OKX to delist BBB and CCC spot trading pairs", 10),
             item("okx", "OKX to delist perpetual futures for DDDUSDT", 11),               # not spot
             item("bitget", "Bitget Will Delist EEE/USDT Spot Trading Pair on March 9, 2026", 5)]  # one pair: not the asset
    first = followers.first_announced(items)
    assert first == {"binance": {"AAA": T0, "BBB": T0}, "okx": {"BBB": T0 + timedelta(days=10), "CCC": T0 + timedelta(days=10)}}


def test_pair_table_counts_only_assets_both_delisted_and_says_who_went_first():
    first = {"binance": {"A": T0, "B": T0 + timedelta(days=5), "C": T0 + timedelta(days=40)},
             "okx": {"A": T0 + timedelta(days=10), "B": T0 + timedelta(days=1), "C": T0 + timedelta(days=60), "D": T0}}
    [row] = [r for r in followers.pair_table(first) if (r["a"], r["b"]) == ("binance", "okx")]
    assert row["both"] == 3 and row["a_first"] == 2 and row["b_first"] == 1 and row["same_day"] == 0
    assert row["median_lag_when_a_first"] == 15 and row["median_lag_when_b_first"] == 4
    assert row["assets_a"] == 3 and row["assets_b"] == 4
    # by hand: A is +10 d and C +20 d after binance (both inside 30 d), B is okx 4 d earlier
    assert row["a_first_within_window"] == 2 and row["b_first_within_window"] == 1


def test_a_pair_with_few_shared_assets_is_marked_insufficient():
    first = {"binance": {"A": T0, "B": T0}, "okx": {"A": T0 + timedelta(days=3), "B": T0 + timedelta(days=3)}}
    [row] = [r for r in followers.pair_table(first) if (r["a"], r["b"]) == ("binance", "okx")]
    assert row["both"] == 2 and row["sufficient"] is False


def test_history_follows_okx_pages_and_bitget_cursor_until_the_end(monkeypatch):
    pages = {"okx": [[{"title": "OKX to delist A spot trading pairs", "url": "u1", "pTime": "1772323200000"}],
                     [{"title": "OKX to delist B spot trading pairs", "url": "u2", "pTime": "1770000000000"}]]}
    bitget = [[{"annId": "9", "annTitle": "t9", "annUrl": "u9", "cTime": "1772323200000"}],
              [{"annId": "8", "annTitle": "t8", "annUrl": "u8", "cTime": "1770000000000"}], []]
    seen = []

    def fake(url, **_):
        seen.append(url)
        if "okx.com" in url:
            page = int(url.rsplit("page=", 1)[1])
            return {"data": [{"totalPage": "2", "details": pages["okx"][page - 1]}]}
        cursor = url.split("cursor=")[1] if "cursor=" in url else None
        return {"data": bitget[{None: 0, "9": 1, "8": 2}[cursor]]}

    monkeypatch.setattr(history, "get_json", fake)
    monkeypatch.setattr(history.time, "sleep", lambda s: None)
    assert [i["url"] for i in history.fetch("okx", pages=5)] == ["u1", "u2"]
    assert [i["id"] for i in history.fetch("bitget", pages=5)] == ["9", "8"]


def test_cache_is_reused_when_fresh_and_refetched_when_asked(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(history, "fetch", lambda ex, pages: calls.append(ex) or [item(ex, "x", 0)])
    folder = tmp_path / "h"
    history.load("okx", pages=3, folder=folder)
    history.load("okx", pages=3, folder=folder)
    assert calls == ["okx"]
    history.load("okx", pages=3, folder=folder, refresh=True)
    assert calls == ["okx", "okx"]
