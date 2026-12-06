"""The warning board: independent signs per coin, each with its own source. Never a score or a forecast."""
import json
from datetime import datetime, timedelta, timezone

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import board

NOW = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)
FUTURE = (NOW + timedelta(days=5)).isoformat()
OPEN = {"deposit": True, "withdraw": True}
CLOSED = {"deposit": False, "withdraw": False}
FILLER = [f"F{i}" for i in range(30)]       # ordinary coins: they make a closed wallet rare on that exchange


def memory(tmp_path, tags=None, wallets=None, schedules=None, events=None, snapshots=None, filler=True):
    for sub in ("state", "event_log", "symbol_snapshots"):
        (tmp_path / sub).mkdir(exist_ok=True)

    def state(name, content):
        (tmp_path / "state" / f"watch.{name}.json").write_text(json.dumps({"state": content}))

    snapshots = {k: list(v) for k, v in (snapshots or {}).items()}
    for exchange, content in (tags or {}).items():
        state(f"risk_tag.{exchange}", content)
    for exchange, content in (wallets or {}).items():
        state(f"wallet.{exchange}", {**content, **({c: OPEN for c in FILLER} if filler else {})})
        if filler:
            snapshots.setdefault(exchange, []).extend(f"{c}/USDT" for c in FILLER)
    for exchange, content in (schedules or {}).items():
        state(f"schedule.{exchange}", content)
    (tmp_path / "event_log" / "1.json").write_text(json.dumps(events or []))
    for exchange, symbols in snapshots.items():
        (tmp_path / "symbol_snapshots" / f"{exchange}.json").write_text(
            json.dumps({s: {"type": "spot", "active": True} for s in symbols}))
    return tmp_path


def entry(rows, base):
    return next((r for r in rows if r["base"] == base), None)


def test_signs_of_different_kinds_make_separate_families_with_their_own_source(tmp_path):
    mem = memory(
        tmp_path,
        tags={"binance": {"FOO": ["Monitoring"], "BAR": []}, "gate": {"FOO/USDT": ["ST"]}},
        wallets={"kucoin": {"FOO": CLOSED, "BAR": OPEN}},
        snapshots={"binance": ["FOO/USDT", "BAR/USDT"], "kucoin": ["FOO/USDT"], "gate": ["FOO/USDT"]})
    rows = board.build(memory=mem, now=NOW, min_families=1)
    foo = entry(rows, "FOO")
    assert foo["n_families"] == 2 and set(foo["families"]) == {"risk tag", "wallet"}
    assert {s["exchange"] for s in foo["families"]["risk tag"]} == {"binance", "gate"}
    assert foo["families"]["wallet"][0]["exchange"] == "kucoin" and foo["listed_on"] == ["binance", "gate", "kucoin"]
    assert entry(rows, "BAR") is None            # a clean coin is not on the board


def test_two_exchanges_flagging_one_kind_is_still_one_family(tmp_path):
    mem = memory(tmp_path, tags={"binance": {"FOO": ["Monitoring"]}, "kucoin": {"FOO/USDT": ["ST"]}},
                 snapshots={"binance": ["FOO/USDT"], "kucoin": ["FOO/USDT"]})
    assert entry(board.build(memory=mem, now=NOW, min_families=1), "FOO")["n_families"] == 1
    assert board.build(memory=mem, now=NOW) == []           # the default asks for two independent kinds


def test_delisting_elsewhere_comes_from_schedules_and_announcements_still_ahead(tmp_path):
    mem = memory(
        tmp_path, snapshots={"binance": ["FOO/USDT", "BAR/USDT"], "okx": ["FOO/USDT"], "kucoin": ["BAR/USDT"]},
        schedules={"okx": {"FOO/USDT": FUTURE, "OLD/USDT": (NOW - timedelta(days=2)).isoformat(), "NONE/USDT": None}},
        events=[{"event_type": "DELISTING_ANNOUNCED", "exchange": "kucoin", "base": "BAR", "symbol": "BAR",
                 "effective_at": FUTURE, "announced_at": NOW.isoformat()},
                {"event_type": "DELISTING_ANNOUNCED", "exchange": "kucoin", "base": "GONE", "symbol": "GONE",
                 "effective_at": (NOW - timedelta(days=9)).isoformat(), "announced_at": NOW.isoformat()}])
    rows = board.build(memory=mem, now=NOW, min_families=1)
    assert entry(rows, "FOO")["families"]["delisting elsewhere"][0]["exchange"] == "okx"
    assert entry(rows, "FOO")["at_risk_on"] == ["binance"] and entry(rows, "FOO")["leaving"] == ["okx"]
    assert entry(rows, "BAR")["at_risk_on"] == ["binance"]
    assert entry(rows, "OLD") is None and entry(rows, "GONE") is None and entry(rows, "NONE") is None


def test_wallet_with_everything_open_or_only_one_side_closed_is_not_a_sign(tmp_path):
    mem = memory(tmp_path, wallets={"gate": {"FOO": OPEN, "BAR": {"deposit": False, "withdraw": True}}},
                 snapshots={"gate": ["FOO/USDT", "BAR/USDT"]})
    assert board.build(memory=mem, now=NOW, min_families=1) == []


def test_a_closure_that_is_common_on_that_exchange_says_nothing(tmp_path):
    """Gate: a quarter of the coins have both directions closed. One more of them is not a warning."""
    wallets = {f"G{i}": CLOSED for i in range(12)}
    mem = memory(tmp_path, wallets={"gate": wallets}, snapshots={"gate": [f"G{i}/USDT" for i in range(12)]})
    assert board.wallet_closure_rates(mem, board._listed(mem))["gate"] > board.MAX_COMMON_CLOSURE
    assert board.build(memory=mem, now=NOW, min_families=1) == []


def test_a_sign_about_a_market_that_is_not_trading_is_ignored(tmp_path):
    """Binance keeps removed pairs listed as BREAK; a tag on such a coin is stale and must not count."""
    mem = memory(tmp_path, tags={"binance": {"DEAD": ["Monitoring"]}}, snapshots={"kucoin": ["DEAD/USDT"]})
    (mem / "symbol_snapshots" / "binance.json").write_text(json.dumps(
        {"DEAD/USDT": {"type": "spot", "active": False, "info": {"status": "BREAK"}}}))
    listed = board._listed(mem)
    assert listed["DEAD"] == {"kucoin"}
    assert board.build(memory=mem, now=NOW, min_families=1) == []


def test_most_independent_signs_first_and_the_exchange_filter(tmp_path):
    mem = memory(
        tmp_path, tags={"binance": {"A": ["Monitoring"], "B": ["Monitoring"]}},
        wallets={"gate": {"A": CLOSED, "B": OPEN}, "kucoin": {"A": OPEN}},
        schedules={"okx": {"A/USDT": FUTURE}},
        snapshots={"binance": ["A/USDT", "B/USDT"], "okx": ["A/USDT"], "gate": ["A/USDT", "B/USDT"]})
    rows = board.build(memory=mem, now=NOW, min_families=1)
    assert [r["base"] for r in rows] == ["A", "B"] and rows[0]["n_families"] == 3
    only = board.build(memory=mem, now=NOW, min_families=1, listed_on="binance")
    assert [r["base"] for r in only] == ["A", "B"]
    assert board.build(memory=mem, now=NOW, min_families=1, listed_on="okx") == []     # okx is the one leaving


def test_signs_an_exchange_shows_only_because_it_is_delisting_do_not_count_as_evidence(tmp_path):
    """KuCoin: ST tag + closed wallet + announced delisting are one decision. Binance trades the coin and has
    only a closed wallet: two kinds (that wallet, and KuCoin's delisting), not four."""
    mem = memory(
        tmp_path, tags={"kucoin": {"HIGH/USDT": ["ST"]}},
        wallets={"kucoin": {"HIGH": CLOSED}, "binance": {"HIGH": CLOSED}},
        events=[{"event_type": "DELISTING_ANNOUNCED", "exchange": "kucoin", "base": "HIGH", "symbol": "HIGH",
                 "effective_at": FUTURE, "announced_at": NOW.isoformat()}],
        snapshots={"binance": ["HIGH/USDT"], "kucoin": ["HIGH/USDT"]})
    [row] = board.build(memory=mem, now=NOW)
    assert row["n_families"] == 2 and set(row["families"]) == {"wallet", "delisting elsewhere"}
    assert [s["exchange"] for s in row["families"]["wallet"]] == ["binance"]
    assert row["at_risk_on"] == ["binance"] and row["leaving"] == ["kucoin"]


def test_a_coin_only_on_the_exchange_that_is_removing_it_is_not_a_warning(tmp_path):
    mem = memory(tmp_path, tags={"gate": {"ACA/USDT": ["ST"]}}, wallets={"gate": {"ACA": CLOSED}},
                 schedules={"gate": {"ACA/USDT": FUTURE}}, snapshots={"gate": ["ACA/USDT"]})
    assert board.build(memory=mem, now=NOW) == []


def test_daily_snapshot_is_written_once_per_day_and_keeps_only_coins_at_risk_on_binance(tmp_path):
    mem = memory(tmp_path, tags={"binance": {"FOO": ["Monitoring"], "ZED": ["Monitoring"]}},
                 wallets={"gate": {"FOO": CLOSED, "ZED": CLOSED}},
                 snapshots={"binance": ["FOO/USDT"], "gate": ["FOO/USDT", "ZED/USDT"]})
    history = tmp_path / "board_history.jsonl"
    assert board.save_daily(memory=mem, now=NOW, path=history) is True
    assert board.save_daily(memory=mem, now=NOW + timedelta(hours=3), path=history) is False
    assert board.save_daily(memory=mem, now=NOW + timedelta(days=1), path=history) is True
    lines = [json.loads(x) for x in history.read_text().splitlines()]
    assert [x["date"] for x in lines] == ["2026-12-06", "2026-12-07"]
    assert lines[0]["coins"] == {"FOO": ["risk tag", "wallet"]}          # ZED does not trade on binance


def test_check_says_insufficient_until_there_is_enough_history(tmp_path):
    history = tmp_path / "board_history.jsonl"
    history.write_text(json.dumps({"date": "2026-12-06", "coins": {"FOO": ["a", "b"]}, "listed_binance": ["FOO", "Z"]}) + "\n")
    result = board.check(history=history, events=[], now=NOW)
    assert result["status"] == "insufficient" and "days" in result["why"]


def test_check_counts_hits_against_the_base_rate(tmp_path):
    history = tmp_path / "board_history.jsonl"
    rows = []
    for d in range(0, 40):
        day = (NOW - timedelta(days=60 - d)).date().isoformat()
        rows.append({"date": day, "coins": {"AAA": ["x", "y"], "BBB": ["x", "y"]},
                     "listed_binance": ["AAA", "BBB"] + [f"C{i}" for i in range(98)]})
    history.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    events = [{"event_type": "DELISTING_ANNOUNCED", "exchange": "binance", "base": "AAA", "symbol": "AAA",
               "announced_at": (NOW - timedelta(days=40)).isoformat()}]
    result = board.check(history=history, events=events, now=NOW, horizon_days=30, min_days=14)
    assert result["status"] == "measured"
    # 40 daily boards, but only the 31 oldest have their 30 days behind them: 31 days x 2 coins
    assert result["coin_days"] == 62
    # AAA was announced 40 days ago: the 21 days whose next 30 days contain it are hits (BBB never)
    assert result["hit_coin_days"] == 21 and result["hit_rate"] == round(21 / 62, 4)
    assert result["base_rate"] == round(21 / (31 * 100), 4)
