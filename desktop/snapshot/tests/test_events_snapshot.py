import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from snapshot import events  # noqa: E402

NOW = 1_800_000_000.0
H, D = 3600, 86400
A015 = "agents/A015_Exchange_Listing_Delisting_Intelligence"
A005 = "agents/A005_Market_Data_Intelligence"


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def log(root: Path, base: str, ts: float, evs: list[dict], tag="x"):
    d = root / base / "memory" / "event_log"
    d.mkdir(parents=True, exist_ok=True)
    (d / (datetime.fromtimestamp(ts, timezone.utc).strftime("%Y%m%dT%H%M%S") + f"000000-000-{tag}.json")).write_text(json.dumps(evs))


def db(path: Path, ddl: str, rows: list[tuple], insert: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.execute(ddl)
    con.executemany(insert, rows)
    con.commit()
    con.close()


@pytest.fixture
def tree(tmp_path):
    (tmp_path / A015).mkdir(parents=True)
    (tmp_path / A015 / "agent.yaml").write_text(
        "id: A015\nevidence:\n  detectors:\n    - {id: DELISTING_ANNOUNCED, maturity: validated, validated_for: [binance]}\n    - {id: WALLET_STATUS_CHANGED, maturity: implemented}\n")
    ann = {"event_type": "DELISTING_ANNOUNCED", "symbol": "ABC", "base": "ABC", "detected_via": "announcement-text", "title": "Binance will delist ABC",
           "effective_at": iso(NOW + 3 * D)}
    log(tmp_path, A015, NOW - 2 * H, [{**ann, "exchange": "binance", "detected_at": iso(NOW - 2 * H)}], "binance")
    log(tmp_path, A015, NOW - 3 * H, [{**ann, "exchange": "okx", "symbol": "XYZ", "base": "XYZ", "title": "OKX to delist XYZ", "detected_at": iso(NOW - 3 * H)}], "okx")
    log(tmp_path, A015, NOW - 4 * H, [{"event_type": "WALLET_STATUS_CHANGED", "exchange": "gate", "symbol": "VTIX", "detected_at": iso(NOW - 4 * H),
                                       "deposit_enabled": False, "withdraw_enabled": False, "detected_via": "exchange-wallet-status"}], "gate")
    log(tmp_path, A015, NOW - 20 * D, [{"event_type": "NEW_LISTING", "exchange": "okx", "symbol": "OLD", "detected_at": iso(NOW - 20 * D)}], "old")
    # returns are percent points, as A015 stores them
    (tmp_path / A015 / "memory" / "outcomes.json").write_text(json.dumps({
        f"DELISTING_ANNOUNCED|binance|B{i}|d": {"event_type": "DELISTING_ANNOUNCED", "exchange": "binance", "base": f"B{i}", "returns": {"24h": r, "7d": r * 2}}
        for i, r in enumerate([-10, -20, -30, -40])}))
    log(tmp_path, A005, NOW - H, [{"event_type": "VOLUME_BURST", "symbol": "ETH/USDT", "observed_at": iso(NOW - H), "measured": {"volume_burst_z": 5.1}, "observed_window_s": 300}], "a005")
    db(tmp_path / "data/arb/arb.db", "CREATE TABLE episodes (id INTEGER PRIMARY KEY, coin TEXT, buy TEXT, sell TEXT, opened_at REAL, signal_pnl_usdt REAL, signal_books TEXT, confirmed_at REAL, confirm_pnl_usdt REAL, confirm_books TEXT, closed_at REAL)",
       [(1, "SHIB", "htx", "poloniex", NOW - 5 * H, 0.27, "{}", NOW - 5 * H + 9, 0.03, "{}", None)], "INSERT INTO episodes VALUES (?,?,?,?,?,?,?,?,?,?,?)")
    db(tmp_path / "agents/A002_News_Intelligence/data/processed/a002.db",
       "CREATE TABLE narratives (id INTEGER PRIMARY KEY, claim_text TEXT, status TEXT, first_seen TEXT, last_seen TEXT, mention_count INT, source_count INT)",
       [(1, "Exchange hack rumour", "spreading", iso(NOW - 6 * H), iso(NOW - H), 5, 2)], "INSERT INTO narratives VALUES (?,?,?,?,?,?,?)")
    db(tmp_path / "agents/A003_DeFi_Flow_Intelligence/memory/a003.db",
       "CREATE TABLE shadow (detector TEXT, subject TEXT, day TEXT, first_seen INT, text TEXT, outcome TEXT, note TEXT, labelled_at TEXT)",
       [("DET-DEFI-DRAIN-02", "pool1", "d", int(NOW - 7 * H), "Observed pool liquidity -35.3% vs 58d baseline.", None, None, None)], "INSERT INTO shadow VALUES (?,?,?,?,?,?,?,?)")
    return tmp_path


def snap(tree, **kw):
    return events.snapshot(tree, NOW, window_h=kw.pop("window_h", 24), **kw)


def test_only_binance_delisting_announced_is_validated(tree):
    s = snap(tree)
    assert [(r["agent"], r["title"]) for r in s["validated"]] == [("A015", "Binance will delist ABC")]
    titles = [r["title"] for r in s["unvalidated"]]
    assert "OKX to delist XYZ" in titles and not any("Binance will delist" in t for t in titles)
    assert all(r["validated"] is False for r in s["unvalidated"])
    assert s["validated"][0]["effectiveAt"] and s["validated"][0]["exchange"] == "binance" and s["validated"][0]["base"] == "ABC"


def test_regression_frequent_noise_cannot_crowd_out_rare_events(tree):
    log(tree, A015, NOW - 10 * 60, [{"event_type": "WALLET_STATUS_CHANGED", "exchange": "gate", "symbol": f"N{i}", "detected_at": iso(NOW - 10 * 60 + i)} for i in range(60)], "noise")
    s = snap(tree)
    assert any(r["title"] == "OKX to delist XYZ" for r in s["unvalidated"])
    assert sum(r["kind"] == "WALLET_STATUS_CHANGED" for r in s["unvalidated"]) == events.CAP_KIND


def test_window_excludes_older_events_and_rows_are_newest_first(tree):
    s = snap(tree)
    assert not any("OLD" in r["title"] for r in s["unvalidated"])
    ts = [r["t"] for r in s["unvalidated"]]
    assert ts == sorted(ts, reverse=True)
    assert {"A015", "A005", "A013", "A002", "A003"} <= {r["agent"] for r in s["unvalidated"]}


def test_coming_up_lists_future_effective_times_once(tree):
    up = snap(tree)["upcoming"]
    assert {r["title"] for r in up} == {"binance: ABC delisting takes effect", "okx: XYZ delisting takes effect"}
    assert up[0]["t"] <= up[1]["t"]


def test_aftermath_is_measured_and_says_when_too_few(tree):
    a = snap(tree)["aftermath"]
    assert (a["n"], a["median24h"], a["median7d"], a["tooFew"]) == (4, -25, -50, True)


def test_regression_a_horizon_without_a_price_is_ignored_not_a_crash(tree):
    path = tree / A015 / "memory" / "outcomes.json"
    out = json.loads(path.read_text())
    out["DELISTING_ANNOUNCED|binance|NOPRICE|d"] = {"event_type": "DELISTING_ANNOUNCED", "exchange": "binance", "base": "NOPRICE", "returns": {"24h": None, "7d": None}}
    out["DELISTING_ANNOUNCED|binance|HALF|d"] = {"event_type": "DELISTING_ANNOUNCED", "exchange": "binance", "base": "HALF", "returns": {"24h": -50, "7d": None}}
    path.write_text(json.dumps(out))
    a = snap(tree)["aftermath"]
    assert a["n"] == 5 and a["median7d"] == -50 and a["median24h"] == -30  # 24 h: five prices; 7 d: the four that have one


def test_missing_store_is_a_coverage_error_not_a_crash(tree):
    (tree / "data/arb/arb.db").unlink()
    cov = snap(tree)["coverage"]
    assert cov["A013"]["ok"] is False and cov["A013"]["error"]
    assert cov["A015"]["ok"] is True


def test_empty_window_returns_no_rows_but_coverage_proves_the_window_was_read(tree):
    s = snap(tree, window_h=1)
    assert s["validated"] == []
    cov = s["coverage"]["A015"]
    assert cov["ok"] is True and cov["newest"] is not None and cov["shown"] == 0


def test_cap_per_event_type_counts_the_hidden_rows(tree):
    log(tree, A005, NOW - 30 * 60, [{"event_type": "VOLUME_BURST", "symbol": f"C{i}/USDT", "observed_at": iso(NOW - 30 * 60), "measured": {}} for i in range(40)], "many")
    cov = snap(tree)["coverage"]["A005"]
    assert cov["shown"] == events.CAP_KIND and cov["hidden"] == 41 - events.CAP_KIND


def test_us_records_only_when_asked(tree):
    db(tree / "data/processed/a007.db", "CREATE TABLE congress_trades (id TEXT, politician TEXT, party TEXT, ticker TEXT, side TEXT, transaction_date TEXT, filing_date TEXT, amount_min REAL, amount_max REAL)",
       [("1", "A Member", "D", "NVDA", "buy", "2026-12-01", iso(NOW - 2 * H)[:10], 1000, 15000)], "INSERT INTO congress_trades VALUES (?,?,?,?,?,?,?,?,?)")
    assert "A007" not in snap(tree)["coverage"]
    s = snap(tree, include_us=True)
    assert any(r["agent"] == "A007" for r in s["unvalidated"])




def test_a_hack_report_shows_once_with_its_coin_and_never_as_validated(tree):
    con = sqlite3.connect(tree / "agents/A003_DeFi_Flow_Intelligence/memory/a003.db")
    con.execute("CREATE TABLE incident (source TEXT, key TEXT, day TEXT, name TEXT, usd REAL, method TEXT, coin TEXT, alert_ms INT, first_seen INT, news INT)")
    con.executemany("INSERT INTO incident VALUES (?,?,?,?,?,?,?,?,?,?)", [
        ("defillama", "onyx", "d", "Onyx", 12e6, None, "XCN", None, int(NOW - H), 1),
        ("slowmist", "onyx", "d", "Onyx L1", 17e6, "Contract", "XCN", int((NOW - 4 * H) * 1000), int(NOW - 2 * H), 1),
        ("slowmist", "old", "d", "Old", 9e6, None, None, None, int(NOW - 2 * H), 0)])
    con.commit()
    con.close()
    got = [r for r in snap(tree)["unvalidated"] if r["kind"] == "HACK_REPORTED"]
    assert [(r["title"], r["base"]) for r in got] == [("Onyx L1 hacked: $17.0M (coin XCN)", "XCN")]
    assert "2 h after the alert" in got[0]["basis"]


def test_a_jump_of_open_interest_is_one_row_even_when_written_twice(tree):
    e = {"event_type": "OPEN_INTEREST_JUMP", "symbol": "NEAR/USDT", "event_id": "evt_1", "measured": {"oi_change_24h_pct": 31.2, "samples": 340}}
    for i in (1, 2):
        log(tree, A005, NOW - i * 600, [{**e, "observed_at": iso(NOW - i * 600)}], f"jump{i}")
    got = [r["title"] for r in snap(tree)["unvalidated"] if r["kind"] == "OPEN_INTEREST_JUMP"]
    assert got == ["NEAR/USDT: open interest +31.2% in 24 h, unusual for this coin"]


def macro_file(tree, as_of=NOW, **sources):
    rel = lambda i, t, **f: {"id": i, "group": i.split(":")[0], "day": "d", "at": iso(t), "timed": True, "country": "US", "title": i, "moves": {"crypto": 2.1, "forex": 3.0}, "quiet": [iso(t - 1800), iso(t + 3600)],  # noqa: E731
                             "source": "s", "note": None, "figures": {"Core CPI m/m": {"forecast": "0.3%", "previous": "0.2%", "actual": None, **f}}}
    p = tree / "data/macro/calendar.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"schema": 1, "as_of": iso(as_of), "sources": sources, "events": [
        rel("cpi:far", NOW + 60 * D), rel("cpi:next", NOW + 3 * D), rel("cpi:out", NOW - 5 * H, actual="0.4%", surprise=.1), rel("cpi:old", NOW - 9 * D, actual="0.1%")]}))


def test_the_macro_calendar_shows_what_is_out_and_what_comes(tree):
    macro_file(tree, fed={"error": "OSError: no line"}, bea={"error": None})
    m = snap(tree)["macro"]
    assert ([e["id"] for e in m["next"]], [e["id"] for e in m["past"]]) == (["cpi:next"], ["cpi:out"])
    assert m["past"][0]["figures"] == [{"name": "Core CPI m/m", "forecast": "0.3%", "forecast_from": None, "expected": None, "previous": "0.2%", "actual": "0.4%", "surprise": .1}]
    assert m["next"][0]["moves"] == {"crypto": 2.1, "forex": 3.0} and m["context"] is None
    (tree / "data/macro/context.json").write_text(json.dumps({"schema": 1, "parts": {"fed": {"read_at": iso(NOW), "tried_at": iso(NOW), "error": None, "data": {"rate": 4.25}}}}))
    assert snap(tree)["macro"]["context"] == {"fed": {"data": {"rate": 4.25}, "readAt": iso(NOW), "error": None}}
    assert (m["ok"], m["stale"], m["failed"]) == (True, False, ["fed"]) and snap(tree)["coverage"]["A006"]["ok"]


def test_a_missing_or_old_calendar_is_a_gap_not_a_quiet_week(tree):
    s = snap(tree)
    assert s["macro"]["ok"] is False and "has not run yet" in s["coverage"]["A006"]["error"] and s["coverage"]["A015"]["ok"]
    macro_file(tree, as_of=NOW - 2 * D)
    assert snap(tree)["macro"]["stale"] is True
    (tree / "data/macro/calendar.json").write_text("{torn")
    assert snap(tree)["macro"]["ok"] is False


def test_the_days_the_laptop_is_woken_come_with_the_calendar(tree):
    macro_file(tree)
    assert snap(tree)["macro"]["wake"] is None, "no task, no promise"
    f = tree / "data/macro/wake.json"
    t = lambda at, i: {"start": iso(at), "ids": [i], "titles": [i]}  # noqa: E731
    f.write_text(json.dumps({"schema": 1, "renewed_at": iso(NOW), "tried_at": iso(NOW), "error": None, "times": [t(NOW - 2 * H, "old"), t(NOW + 3 * D, "cpi:next")]}))
    assert snap(tree)["macro"]["wake"] == {"renewedAt": iso(NOW), "error": None, "times": [t(NOW + 3 * D, "cpi:next")]}
    f.write_text("{torn")
    assert snap(tree)["macro"]["wake"]["error"]
