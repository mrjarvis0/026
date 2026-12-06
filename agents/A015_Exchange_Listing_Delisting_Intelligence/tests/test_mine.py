"""events --mine: only the coins T01 trades or holds and A005 follows."""
import json
import os
import time

import pytest

from agents.A015_Exchange_Listing_Delisting_Intelligence import cli
from agents.A015_Exchange_Listing_Delisting_Intelligence.core import calendar, mine


def market(tmp_path, watchlist=("BTC/USDT",), light=("ETH/USDT", "SOL/USDT"), full=("BTC/USDT",), age_s=0):
    folder = tmp_path / "market"
    folder.mkdir(exist_ok=True)
    if watchlist is not None:
        (folder / "watchlist.json").write_text(json.dumps({"symbols": list(watchlist)}))
    if light is not None:
        live = folder / "live.json"
        live.write_text(json.dumps({"symbols": dict.fromkeys(full, {}), "light": dict.fromkeys(light, {})}))
        old = time.time() - age_s
        os.utime(live, (old, old))
    return folder


def test_coins_come_from_both_files_as_base_assets(tmp_path):
    result = mine.load(market(tmp_path, watchlist=("BTC/USDT", "XRP/USDT")))
    assert result["coins"] == {"BTC", "ETH", "SOL", "XRP"} and not result["notes"]


def test_one_missing_or_broken_file_is_said_and_both_missing_is_an_error(tmp_path):
    folder = market(tmp_path, light=None)
    result = mine.load(folder)
    assert result["coins"] == {"BTC"} and any("live.json" in n for n in result["notes"])
    (folder / "watchlist.json").write_text("{broken")
    with pytest.raises(mine.MineError):
        mine.load(folder)


def test_an_old_feed_list_is_flagged_not_hidden(tmp_path):
    result = mine.load(market(tmp_path, age_s=44 * 3600))
    assert result["coins"] >= {"ETH"} and any("44 h old" in n for n in result["notes"])


def test_calendar_filters_by_a_set_of_coins_and_keeps_binance_maintenance(tmp_path):
    (tmp_path / "state").mkdir()
    (tmp_path / "event_log").mkdir()
    (tmp_path / "state" / "watch.schedule.okx.json").write_text(json.dumps(
        {"state": {"ETH/USDT": "2099-01-01T00:00:00+00:00", "ZZZ/USDT": "2099-01-01T00:00:00+00:00"}}))
    (tmp_path / "state" / "watch.maintenance.binance.json").write_text(json.dumps({"state": {
        "m": {"title": "System maintenance", "starts_at": "2099-01-02T00:00:00+00:00",
              "ends_at": "2099-01-02T01:00:00+00:00", "status": "scheduled"}}}))
    (tmp_path / "state" / "watch.maintenance.kraken.json").write_text(json.dumps({"state": {
        "m": {"title": "Kraken thing", "starts_at": "2099-01-02T00:00:00+00:00",
              "ends_at": "2099-01-02T01:00:00+00:00", "status": "scheduled"}}}))
    rows = calendar.build(memory=tmp_path, coins={"ETH"})["upcoming"]
    assert sorted(r["subject"] for r in rows) == ["ETH/USDT", "System maintenance"]


def test_events_mine_says_what_it_checked_and_what_it_found(tmp_path, monkeypatch, capsys):
    folder = market(tmp_path)
    monkeypatch.setattr(calendar, "_MEMORY", tmp_path / "mem")
    code = cli.main(["events", "--mine", "--market-dir", str(folder)])
    out = capsys.readouterr().out
    assert "mine: 3 coins" in out and "BTC" in out
    assert code == 1 and "nothing has been read yet" in out       # no source has run in this temp memory


def test_events_mine_refuses_to_guess_when_no_coin_list_exists(tmp_path, capsys):
    assert cli.main(["events", "--mine", "--market-dir", str(tmp_path / "nothing")]) == 1
    assert "no coin list" in capsys.readouterr().out
