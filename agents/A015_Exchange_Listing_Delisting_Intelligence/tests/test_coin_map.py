import json

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import coin_map


def test_where_lists_markets_and_warnings_and_says_what_it_searched(tmp_path):
    snaps, state = tmp_path / "symbol_snapshots", tmp_path / "state"
    snaps.mkdir()
    state.mkdir()
    (snaps / "okx.json").write_text(json.dumps({
        "FOO/USDT": {"type": "spot", "info": {"state": "live"}}, "FOOD/USDT": {"type": "spot"},
        "FOO/USDT:USDT": {"type": "swap"}}))
    (snaps / "okx.swap.json").write_text(json.dumps({"FOO/USDT:USDT": {"type": "swap", "active": True}}))
    (state / "watch.wallet.gate.json").write_text(json.dumps(
        {"state": {"FOO": {"deposit": False, "withdraw": True}}}))
    (state / "watch.schedule.okx.json").write_text(json.dumps(
        {"state": {"FOO/USDT": "2026-12-14T08:00:00+00:00", "BAR/USDT": "2026-12-14T08:00:00+00:00"}}))
    (state / "watch.announcement_listing.okx.json").write_text(json.dumps({"state": {"https://x/1": {}}}))
    result = coin_map.where("foo", memory=tmp_path)
    assert [(m["kind"], m["symbol"], m["status"]) for m in result["markets"]] == [
        ("spot", "FOO/USDT", "live"), ("swap", "FOO/USDT:USDT", "?")]
    assert result["notes"] == ["gate: deposit OFF, withdraw on",
                               "okx: FOO/USDT scheduled for removal at 2026-12-14T08:00:00+00:00"]
    assert len(result["searched"]) == 2
