from agents.A013_Arbitrage_Detection_Intelligence import cli
from agents.A013_Arbitrage_Detection_Intelligence.core import config
from agents.A013_Arbitrage_Detection_Intelligence.core.report import build_report
from agents.A013_Arbitrage_Detection_Intelligence.core.store import Store
from agents.A013_Arbitrage_Detection_Intelligence.core.types import Route

NOW = 100 * 3600.0
CKB = Route("CKB", "gate", "kucoin")


def seed(store):
    ids = []
    for i, pnl in enumerate([1.0, 0.5, -0.2, None]):         # 4 confirmed: 2 profitable, 1 loss, 1 unmeasurable
        opened = NOW - 3600 + i * 100
        eid = store.open_episode(CKB, opened, {}, 0.5)
        store.set_confirm(eid, opened + 2, {}, pnl)
        ids.append((eid, opened))
    store.open_episode(Route("API3", "gate", "htx"), NOW - 600, {}, 0.5)       # never confirmed
    store.close_episode(ids[0][0], ids[0][1] + 30)
    store.close_episode(ids[1][0], ids[1][1] + 90)
    store.add_rejections(NOW - 100, {"different_contract": 12, "wallet_closed": 3})
    for i in range(10):
        store.add_coverage(NOW - 1000 + i, ["kucoin"] + (["gate"] if i else []), [] if i else ["gate"], 0)


def test_report_lines(tmp_path):
    store = Store(tmp_path / "r.db")
    seed(store)
    text = build_report(store, config.load(), NOW, hours=24)
    lines = text.splitlines()
    assert lines[0] == "A013 report - last 24h"
    assert "episodes: 5 (confirmed 4)" in lines
    assert "still profitable on confirm book: 2 of 4 (50%)" in lines
    assert "median open time: 60s" in lines
    assert lines.index("  different_contract  12") < lines.index("  wallet_closed  3")
    assert "  CKB gate<->kucoin  4 episodes  +1.30 USDT" in lines
    assert "  gate  answered 90% of cycles" in lines
    assert "  kucoin  answered 100% of cycles" in lines


def test_empty_store_message(tmp_path):
    assert build_report(Store(tmp_path / "e.db"), config.load(), NOW) == "no data yet - run the recorder first"


def test_report_cli_prints_report(capsys, monkeypatch):
    monkeypatch.setattr(cli, "_now", lambda: NOW)
    seed(Store(config.DB_PATH))
    assert cli.main(["report", "--hours", "24"]) == 0
    assert "episodes: 5 (confirmed 4)" in capsys.readouterr().out
