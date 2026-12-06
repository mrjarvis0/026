"""The fast announcement check: only announcements, exit code 10 when there is news."""
from agents.A015_Exchange_Listing_Delisting_Intelligence import cli
from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import watch_sources


def fake(reports_per_source, failed=()):
    def run_all(only_kind=None, kinds=None, skip=None):
        run_all.asked = (only_kind, kinds, skip)
        return {name: ({"ok": False, "error": "429", "reports": [], "baseline": False, "spot_markets": 0}
                       if name in failed else
                       {"ok": True, "error": None, "reports": [{"event_type": "X", "symbol": "A"}] * n,
                        "baseline": False, "spot_markets": 20})
                for name, n in reports_per_source.items()}
    return run_all


def test_fast_reads_only_announcements_and_signals_news_with_code_10(monkeypatch):
    stub = fake({"a": 0, "b": 2})
    monkeypatch.setattr(watch_sources, "run_all", stub)
    assert cli.main(["fast"]) == 10
    assert stub.asked[1] == watch_sources.ANNOUNCEMENT_KINDS


def test_fast_is_quiet_zero_without_news(monkeypatch):
    monkeypatch.setattr(watch_sources, "run_all", fake({"a": 0, "b": 0}))
    assert cli.main(["fast"]) == 0


def test_one_blocked_source_does_not_fail_the_check_but_all_blocked_does(monkeypatch):
    monkeypatch.setattr(watch_sources, "run_all", fake({"a": 0, "b": 1}, failed=("a",)))
    assert cli.main(["fast"]) == 10
    monkeypatch.setattr(watch_sources, "run_all", fake({"a": 0, "b": 0}, failed=("a", "b")))
    assert cli.main(["fast"]) == 1


def test_the_slow_watch_can_leave_announcements_to_the_fast_check(monkeypatch):
    stub = fake({"a": 0})
    monkeypatch.setattr(watch_sources, "run_all", stub)
    cli.main(["watch", "--skip-announcements"])
    assert stub.asked[2] == watch_sources.ANNOUNCEMENT_KINDS


def test_every_source_result_carries_how_long_it_took(monkeypatch):
    from agents.A015_Exchange_Listing_Delisting_Intelligence.core import watch_plan
    monkeypatch.setattr(watch_plan, "sources", lambda: [("watch.golden.kucoin", "golden", "kucoin")])
    monkeypatch.setattr(watch_sources, "run_one", lambda *a: {"ok": True, "reports": [], "baseline": False,
                                                            "spot_markets": 1, "error": None})
    [result] = watch_sources.run_all().values()
    assert isinstance(result["took_s"], float) and result["took_s"] >= 0


def test_doctor_live_checks_golden_articles_instead_of_reporting_them_unreachable(monkeypatch, capsys):
    """Found in review: the live check indexed its source table by 'golden' and printed a KeyError as FAIL."""
    from agents.A015_Exchange_Listing_Delisting_Intelligence.core import watch_plan
    monkeypatch.setattr(cli.cfg, "exchanges", lambda: {})
    monkeypatch.setattr(watch_plan, "sources", lambda: [("watch.golden.kucoin", "golden", "kucoin"),
                                                        ("watch.wallet.gate", "wallet", "gate")])
    monkeypatch.setattr(watch_sources, "check_golden", lambda ex, g: {"ok": True, "error": None})
    monkeypatch.setattr(watch_sources, "_STATE", {"wallet": lambda ex: {"A": {}}})
    assert cli.doctor_live() == 0
    assert "FAIL" not in capsys.readouterr().out


def test_pending_does_not_count_a_removed_pair_as_listed(tmp_path, monkeypatch):
    import json
    snaps = tmp_path / "symbol_snapshots"
    snaps.mkdir()
    (snaps / "binance.json").write_text(json.dumps({
        "OLD/USDT": {"type": "spot", "active": False, "info": {"status": "BREAK"}},
        "LIVE/USDT": {"type": "spot", "active": True}}))
    monkeypatch.setattr(cli, "_SNAPSHOT_DIR", snaps, raising=False)
    assert cli._listed_bases(["binance"], snapshot_dir=snaps) == {"binance": {"LIVE"}}
