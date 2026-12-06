"""A015 CLI. Run from repo root:  python -m agents.A015_Exchange_Listing_Delisting_Intelligence.cli <command>

Commands: doctor [--live] · poll · watch · fast · listen · events [--mine] · board [--check] · where · follow
          outcomes {update,backfill,report,liquidity} · evaluate · pending · demo      (see README.md)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import config_loader as cfg
from agents.A015_Exchange_Listing_Delisting_Intelligence.core import annotation, board, event_log, followers, mine, outcomes, poll_status
from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors import run_all
from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors.derivatives import detect_derivatives
from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.diff_engine import diff_snapshots


def doctor() -> int:
    ex = cfg.exchanges()
    det = cfg.detectors_cfg()
    evidence = [e for e in ex if cfg.is_evidence_backed(e)]
    status = [e for e in ex if cfg.has_fetch_status(e)]
    print(f"[A015] exchanges configured : {len(ex)}")
    print(f"[A015] evidence-backed       : {evidence}")
    print(f"[A015] fetchStatus exchanges : {status}")
    print(f"[A015] agent_enabled         : {det.get('agent_enabled')}")
    ok = len(ex) >= 3 and len(evidence) == 3 and det.get("agent_enabled") is True
    print("[A015] doctor:", "OK" if ok else "FAIL")
    return 0 if ok else 1


def _changes(old: dict, new: dict, exchange: str) -> list[dict]:
    changes = diff_snapshots(old, new)
    for c in changes:
        c.exchange = exchange
    return [{"exchange": c.exchange, "symbol": c.symbol, "change_type": c.change_type,
             "old_value": c.old_value, "new_value": c.new_value, "detected_at": c.detected_at}
            for c in changes]


def demo() -> int:
    """Offline mock pipeline (no network) — proves the detector pipeline end to end."""
    old = {"BTC/USDT": {"base": "BTC"}, "ETH/USDT": {"base": "ETH"}}
    new = {"BTC/USDT": {"base": "BTC"}, "ETH/USDT": {"base": "ETH"},
           "PEPE/USDT": {"base": "PEPE"},   # new base  -> NEW_LISTING
           "ETH/BTC": {"base": "ETH"}}      # existing base -> PAIR_CHANGE
    results = run_all(_changes(old, new, "binance"), old_snapshot=old, new_snapshot=new)
    for event_type, reports in results.items():
        print(f"\n=== {event_type} ({len(reports)}) ===")
        for r in reports:
            print(f"  {r['exchange']} {r.get('symbol')}: {r.get('historical_context')}")
    return 0


def _log_events(res: dict) -> None:
    """Detect over one exchange's diff and persist the events. Runs BEFORE the snapshot
    advances (poller contract), so a failed write never loses the diff."""
    measured = outcomes.load()
    res["reports"] = run_all(res["changes"], res["old_snapshot"], res["new_snapshot"],
                             evidence=lambda kind, ex: annotation.context_for(kind, ex, measured))
    swaps = res["swaps"]
    if swaps["old"] and swaps["new"]:
        for report in detect_derivatives(res["exchange"], swaps["old"], swaps["new"], swaps["basis"]):
            res["reports"].setdefault(report["event_type"], []).append(report)
    flat = [r for reports in res["reports"].values() for r in reports]
    for report in flat:   # what the bus relay needs to state the window, evidence and coverage honestly
        report.update(snapshot_digest=res["old_digest"], old_snapshot_at=res["old_snapshot_at"],
                      observed_at=res["observed_at"], spot_markets=res["spot_markets"])
    # digest AND time: the same list can recur (delisted, then listed again), which must not reuse an id;
    # a re-detection after a crash sees the same unadvanced snapshot, so its ids stay stable
    event_log.append_events(res["exchange"], flat, f"{res['old_digest']}|{res['old_snapshot_at']}")


def poll(limit: int | None, exchange_ids: list[str] | None = None, partial_ok: bool = False) -> int:
    """Poll, log events durably, print a summary. Exit 1 if any exchange failed — unless
    ``partial_ok`` and at least one succeeded (each exchange's health is in poll_status.json)."""
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import ccxt_market_poller as poller
    failed = 0
    results = poller.poll(exchange_ids, limit=limit, on_changes=_log_events)
    for eid, res in results.items():
        if not res["ok"]:
            failed += 1
            print(f"[A015] {eid}: FAILED - {res['error']}")
        elif res["baseline"]:
            print(f"[A015] {eid}: baseline recorded ({len(res['new_snapshot'])} spot markets), no events")
        else:
            counts = {k: len(v) for k, v in res["reports"].items()}
            print(f"[A015] {eid}: {len(res['changes'])} changes since {res['old_snapshot_at']} -> {counts}")
    try:
        poll_status.write_poll_status(results)
    except OSError as exc:   # a status-file problem must not turn a good poll into a failure
        print(f"[A015] could not write poll_status.json: {exc}")
    return 0 if not failed or (partial_ok and failed < len(results)) else 1


def _print_watch(results: dict[str, dict], quiet: bool = False) -> tuple[int, int]:
    """Print one line per source, save health. Returns (failed, new reports)."""
    failed = new = 0
    for name, res in results.items():
        if not res["ok"]:
            failed += 1
            print(f"[A015] {name}: FAILED - {res['error']}")
            continue
        new += len(res["reports"])
        if quiet and not res["reports"] and not res.get("unread") and not res["baseline"]:
            continue
        label = ("baseline" if res["baseline"] else "ok") + (f" {res['took_s']}s" if res.get("took_s") is not None else "")
        unread = f", {res['unread']} new spot notice(s) could not be read for a coin" if res.get("unread") else ""
        print(f"[A015] {name}: {label}, {res['spot_markets']} entries, {len(res['reports'])} reports{unread}")
        for report in res["reports"][:5]:
            print(f"         {report['event_type']} {report['symbol']} {report.get('effective_at') or ''}")
    try:
        # a first run of a source is a real read of it (unlike a market-list baseline, which checked no diff)
        poll_status.write_poll_status({n: {**r, "baseline": False} for n, r in results.items()})
    except OSError as exc:
        print(f"[A015] could not write poll_status.json: {exc}")
    return failed, new


def watch(kind: str | None = None, partial_ok: bool = False, skip_announcements: bool = False) -> int:
    """Announcements, scheduled delistings, risk tags and wallet status. Same exit rule as ``poll``."""
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import watch_sources

    skip = watch_sources.ANNOUNCEMENT_KINDS if skip_announcements else None
    results = watch_sources.run_all(kind, skip=skip)
    failed, _ = _print_watch(results)
    print(f"[A015] watch: {len(results) - failed}/{len(results)} sources ok")
    return 0 if not failed or (partial_ok and failed < len(results)) else 1


def fast() -> int:
    """Only the announcement lists, cheap enough to run every couple of minutes. Exit 10 = new reports
    (the supervisor then relays at once), 0 = nothing new, 1 = every source failed."""
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import watch_sources

    results = watch_sources.run_all(kinds=watch_sources.ANNOUNCEMENT_KINDS)
    failed, new = _print_watch(results, quiet=True)
    print(f"[A015] fast: {new} new report(s), {len(results) - failed}/{len(results)} sources ok")
    if failed == len(results):
        return 1
    return 10 if new else 0


def _logged_reports() -> list[dict]:
    reports = []
    for path in sorted(event_log.EVENT_LOG_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        reports.extend(r for r in data if isinstance(r, dict))
    return reports


def outcomes_cmd(action: str, pages: int = 5, listing: bool = False) -> int:
    """update: follow up logged events · backfill: past Binance delisting announcements · report: the table."""
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.prices import price_at, volume_before

    if action == "update":
        summary = outcomes.update(_logged_reports(), price_at, volume=volume_before)
        try:
            board.save_daily()           # one board snapshot a day: the history `board --check` will use
        except OSError as exc:
            print(f"[A015] board snapshot not saved: {exc}")
        print(f"[A015] outcomes: {summary['samples']} samples, measured {summary['measured']}, "
              f"errors {summary['errors']}")
        return 1 if summary["errors"] and not summary["measured"] else 0
    if action == "backfill":
        from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors import signals
        from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.text_feeds import announcements as feeds

        kind = "listing" if listing else "delisting"
        items = {i["id"]: i for i in feeds.binance_history(kind, pages)}

        def enrich(item: dict) -> dict:        # a listing's open time is only in the article
            time.sleep(feeds.PACE_S)
            return feeds.with_body(item)

        reports = signals.announcements("binance", {}, items, datetime.now(timezone.utc),
                                        enrich=enrich if listing else None)
        summary = outcomes.update([r for r in reports if r["scope"] == "asset"], price_at, source="backfill",
                                  limit=500, volume=volume_before)
        print(f"[A015] backfill: {len(items)} announcements read, {summary['samples']} samples, "
              f"measured {summary['measured']}, errors {summary['errors']}")
        return 0
    if action == "liquidity":
        rel = annotation.liquidity_relation("DELISTING_ANNOUNCED", "binance")
        if rel is None:
            print("[A015] liquidity: fewer than 20 coins have a measured volume (run `outcomes update`)")
            return 1
        print(f"[A015] binance delisting notices, {rel['n']} coins: rank correlation of the 24 h move with the "
              f"day's volume before = {rel['rho']} (permutation p = {rel['p']}; resampling the "
              f"{rel['occasions']} announcements gives {rel['rho_ci_by_announcement']})")
        for name, b in rel["buckets"].items():
            print(f"       {name:13} n={b['n']:2}  median 24 h {b['median_24h_pct']:>6}%  "
                  f"(median volume ${b['volume_usd_median']:,})")
        print("       " + ("a relation is distinguishable from none; it still describes the past only"
                           if rel["distinguishable_from_none"] else
                           "NOT distinguishable from none: with this many coins, size does not tell us the move"))
        return 0
    rows = outcomes.summarise(outcomes.load())
    if not rows:
        print("[A015] no measured outcomes yet")
        return 0
    print(f"{'event':24}{'exchange':10}{'source':10}{'after':6}{'n':>4}{'times':>6}{'median%':>9}{'vs BTC%':>9}{'down':>6}"
          f"{'no data':>8}  verdict")
    for r in rows:
        show = lambda v: "-" if v is None else v
        print(f"{r['event_type']:24}{r['exchange']:10}{r['source']:10}{r['horizon']:6}{r['n']:>4}{r['occasions']:>6}"
              f"{show(r['median_pct']):>9}{show(r['median_excess_pct']):>9}{show(r['down_share']):>6}"
              f"{r['unavailable']:>8}  {'measured' if r['sufficient'] else 'insufficient sample'}")
    print(f"[A015] descriptive only; below n={outcomes.MIN_SAMPLES} or {outcomes.MIN_OCCASIONS} separate "
          "times is not evidence. "
          "No detector is promoted by this table.")
    return 0


def _listed_bases(exchange_ids, snapshot_dir: Path | None = None) -> dict[str, set]:
    """Base assets trading now per exchange, from the saved poll snapshots (pairs the exchange keeps listed as
    removed, such as Binance's BREAK, do not count)."""
    from agents.A015_Exchange_Listing_Delisting_Intelligence.core.symbols import base_of

    snap_dir = snapshot_dir or Path(__file__).resolve().parent / "memory" / "symbol_snapshots"
    out: dict[str, set] = {}
    for eid in set(exchange_ids):
        bases: set = set()
        snap = snap_dir / f"{eid}.json"
        if snap.exists():
            try:
                for symbol, market in json.loads(snap.read_text(encoding="utf-8")).items():
                    base = base_of(symbol)
                    if base and board._trading(market if isinstance(market, dict) else {}):
                        bases.add(base)
            except (OSError, ValueError):
                pass
        out[eid] = bases
    return out


def pending(stale_days: float, sources: list[str] | None = None) -> int:
    """Show announced listings NOT yet trading (announced, kaafi din ho gaye, still not listed)."""
    from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors.pending_listing import (
        detect_pending_listings,
    )
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.text_feeds import announcements as feeds

    anns, errors = feeds.fetch_all("listing", sources)
    for name, error in errors.items():
        print(f"[A015] {name} announcements unavailable: {error}")
    for ann in anns:
        ann["tokens"] = feeds.parse(ann["title"])["tokens"]
    listed = _listed_bases(a.get("exchange") for a in anns)
    reports = detect_pending_listings(anns, listed, stale_days=stale_days)
    # stalest first; unknown-date last
    reports.sort(key=lambda r: (r["days_since_announcement"] is None, -(r["days_since_announcement"] or 0)))
    stale = sum(1 for r in reports if r["is_stale"])
    print(f"[A015] pending (announced, not yet listed): {len(reports)}  |  stale (>= {stale_days}d): {stale}")
    for r in reports:
        age = f"{r['days_since_announcement']}d ago" if r["days_since_announcement"] is not None else "date unknown"
        flag = "  [STALE]" if r["is_stale"] else ""
        print(f"  {r['exchange']:9} {r['token']:12} announced {age}{flag}")
        print(f"            {r['title']}")
    return 1 if errors and not anns else 0


STALE_MIN = 30


def events_cmd(days: float, exchange: str | None, coin: str | None, limit: int, mine_flag: bool = False,
               market_dir: str | None = None, coin_list: str | None = None) -> int:
    """Upcoming and recent events from saved state, with the sources that could not be read."""
    from agents.A015_Exchange_Listing_Delisting_Intelligence.core import calendar

    coins = None
    if coin_list:
        coins = {c.strip().upper() for c in coin_list.split(",") if c.strip()}
    if mine_flag:
        try:
            found = mine.load(Path(market_dir) if market_dir else None)
        except mine.MineError as exc:
            print(f"[A015] no coin list: {exc}")
            return 1
        coins = (coins or set()) | found["coins"]
        print(f"[A015] mine: {len(found['coins'])} coins ({', '.join(sorted(found['coins'])[:8])}"
              f"{', ...' if len(found['coins']) > 8 else ''})")
        for note in found["notes"]:
            print(f"[A015] note: {note}")
    result = calendar.build(days=days, exchange=exchange, coin=coin, coins=coins)
    status = poll_status.read_poll_status()
    failed = sorted(name for name, st in status.items() if not st.get("ok"))
    newest = max((st.get("polled_at") or "" for st in status.values()), default="")
    if newest and datetime.now(timezone.utc) - datetime.fromisoformat(newest) > timedelta(minutes=STALE_MIN):
        print(f"!! PURANA DATA: aakhri read {newest[:16].replace('T', ' ')} UTC. Supervisor ya `watch` chalayein.")
    for title, rows in (("ABHI CHAL RAHA (ongoing)", result["ongoing"]), ("AANE WALE (upcoming)", result["upcoming"]),
                        (f"HO CHUKE (last {days:g} days)", result["recent"])):
        print(f"\n== {title}: {len(rows)}")
        for row in rows[:limit]:
            at = row["at"][:16].replace("T", " ") if row["time_known"] else f"{row['at'][:10]} --:--"
            print(f"  {at[5:]} {row['exchange']:9} {row['what'][:19]:19} {row['subject'][:30]:30} "
                  f"{_short(row['detail'])}".rstrip())
        if len(rows) > limit:
            print(f"  ... {len(rows) - limit} more (--limit)")
    print(f"\n[A015] times are UTC (--:-- = hour not stated); sources read: {len(status) - len(failed)}, "
          f"failed: {len(failed)}" + (f" ({', '.join(failed[:6])})" if failed else "")
          + (f"; last read {newest[:16].replace('T', ' ')}" if newest else "; nothing has been read yet"))
    return 0 if status else 1


def _short(detail) -> str:
    """The extra column, only where it adds something and fits."""
    text = str(detail or "")
    if text.startswith("http") or text == "announced":
        return ""
    if len(text) > 18 and text[:4].isdigit() and "T" in text:
        text = f"on {text[5:10]}"
    return text[:24]


def evaluate_cmd(pages: int) -> int:
    """Replay past Binance delisting announcements and check each claim against the market list."""
    from agents.A015_Exchange_Listing_Delisting_Intelligence.core import evaluate
    from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors import signals
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.http import get_json
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.prices import price_at
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.text_feeds import announcements as feeds

    items = {i["id"]: i for i in feeds.binance_history("delisting", pages)}
    total, unread = len(items), []

    def enrich(item: dict) -> dict:
        time.sleep(feeds.PACE_S)
        try:
            return feeds.with_body(item)
        except Exception:
            unread.append(item["id"])
            raise

    reports = signals.announcements("binance", {}, items, datetime.now(timezone.utc), enrich=enrich)
    markets = get_json("https://api.binance.com/api/v3/exchangeInfo")["symbols"]
    trading = {f"{m['baseAsset']}/{m['quoteAsset']}" for m in markets if m["status"] == "TRADING"}

    def existed(base: str, announced: datetime) -> bool:
        return any(price_at("binance", f"{base}/{quote}", announced) for quote in ("USDT", "BTC"))

    known = {f"{m['baseAsset']}/{m['quoteAsset']}" for m in markets}
    result = evaluate.delisting_precision(reports, trading, known, existed)
    print(f"[A015] DELISTING_ANNOUNCED on binance: {total} announcements, {result['checked']} claims checked")
    if unread or result["undated"]:
        print(f"       INCOMPLETE: {len(unread)} article(s) not read, {result['undated']} claim(s) without a date")
    print(f"       confirmed {len(result['confirmed'])}, wrong {len(result['wrong'])}, "
          f"unverifiable {len(result['unverifiable'])}")
    for scope, counts in result["by_scope"].items():
        print(f"       {scope:5}: confirmed {counts['confirmed']}, wrong {counts['wrong']}, "
              f"unverifiable {counts['unverifiable']}")
    for name in ("wrong", "unverifiable"):
        if result[name]:
            print(f"       {name}: {', '.join(result[name][:25])}")
    precision = "-" if result["precision"] is None else f"{result['precision']:.1%}"
    print(f"       precision {precision}. This measures; promoting a detector is the operator's decision.")
    return 0 if result["checked"] else 1


def listen_cmd(seconds: float | None) -> int:
    """Gate's announcement push feed. Exits quietly if another listener already runs."""
    import asyncio

    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import listener

    lock = listener.acquire_lock()
    if lock is None:
        print("[A015] a listener is already running")
        return 0
    try:
        return asyncio.run(listener.run(seconds))
    except KeyboardInterrupt:
        return 0
    finally:
        lock.close()


def follow_cmd(pages: int, refresh: bool) -> int:
    """For assets two exchanges both delisted: who announced first, and by how many days (past notices)."""
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import history

    items, errors = [], {}
    for exchange in ("binance", "okx", "bitget"):
        try:
            items += history.load(exchange, pages, refresh=refresh)
        except Exception as exc:  # noqa: BLE001 - one exchange down must not hide the others
            errors[exchange] = f"{type(exc).__name__}: {exc}"
    for exchange, error in errors.items():
        print(f"[A015] {exchange} history unavailable: {error}")
    first = followers.first_announced(items)
    for exchange, assets in sorted(first.items()):
        dates = sorted(d.date().isoformat() for d in assets.values())
        print(f"[A015] {exchange}: {len(assets)} assets delisted as a whole, {dates[0]} to {dates[-1]}")
    for r in followers.pair_table(first):
        if r["a"] > r["b"]:
            continue                          # print each pair once, A<B
        first_a = (f"{r['a']} first {r['a_first']}x, of which within {followers.FOLLOW_WINDOW_DAYS} d: "
                   f"{r['a_first_within_window']}" + (f" (median {r['median_lag_when_a_first']} d earlier)" if r["a_first"] else ""))
        first_b = (f"{r['b']} first {r['b_first']}x, within {followers.FOLLOW_WINDOW_DAYS} d: "
                   f"{r['b_first_within_window']}" + (f" (median {r['median_lag_when_b_first']} d earlier)" if r["b_first"] else ""))
        verdict = "" if r["sufficient"] else f"  <- only {r['both']} shared, below {followers.MIN_SHARED}: not evidence"
        print(f"       {r['a']} / {r['b']}: {r['both']} assets on both | {first_a} | {first_b} | same day {r['same_day']}{verdict}")
    print("[A015] KuCoin keeps only its last few weeks of notices, so it is not in this table. Past notices only; "
          "who delists first says nothing about the next coin by itself.")
    return 0 if first else 1


def board_cmd(min_families: int, exchange: str | None, check: bool) -> int:
    """Coins with independent signs of trouble (facts with sources, not a forecast)."""
    if check:
        result = board.check(events=_logged_reports())
        if result["status"] == "insufficient":
            print(f"[A015] board check: not enough history yet ({result['why']}); {result['days_with_history']} "
                  "daily snapshot(s) kept so far. Nothing is claimed about whether the board leads delistings.")
            return 1
        print(f"[A015] board check: {result['hit_coin_days']} of {result['coin_days']} board coin-days were followed by "
              f"a Binance delisting notice within 30 days ({result['hit_rate']:.1%}); all Binance coins: "
              f"{result['base_rate']:.1%}. {result['note']}")
        return 0
    rows = board.build(min_families=min_families, listed_on=exchange)
    ignored = {e: r for e, r in board.wallet_closure_rates(board._MEMORY, board._listed(board._MEMORY)).items()
               if r > board.MAX_COMMON_CLOSURE}
    if ignored:
        print("[A015] wallet closures ignored as too common on: "
              + ", ".join(f"{e} ({r:.0%} of its coins)" for e, r in sorted(ignored.items())))
    for r in rows:
        print(f"{r['base']:10} {r['n_families']} kinds | still trading (no notice) on: {', '.join(r['at_risk_on'])}"
              + (f" | leaving: {', '.join(r['leaving'])}" if r["leaving"] else ""))
        for family, signs in r["families"].items():
            print(f"             {family}: " + "; ".join(
                f"{s['exchange']} {s['detail']}" + (f" {s['at'][:10]}" if s.get("at") else "") for s in signs))
    print(f"[A015] {len(rows)} coin(s) with >= {min_families} independent kinds of sign"
          + (f", still trading on {exchange}" if exchange else "")
          + ". Facts that sit together, not a forecast; see `board --check` for whether they led delistings.")
    return 0


def where_cmd(token: str) -> int:
    from agents.A015_Exchange_Listing_Delisting_Intelligence.core import coin_map

    result = coin_map.where(token)
    for m in result["markets"]:
        print(f"  {m['exchange']:10} {m['kind']:5} {m['symbol']:22} {m['status']}")
    for note in result["notes"]:
        print(f"  ! {note}")
    print(f"[A015] {token.upper()}: {len(result['markets'])} markets in {len(result['searched'])} snapshot(s)")
    for line in result["searched"]:
        print(f"         searched {line}")
    return 0 if result["searched"] else 1


def doctor_live() -> int:
    """Reach every configured exchange and watch source once. Reads only; saves nothing."""
    from agents.A015_Exchange_Listing_Delisting_Intelligence.core import watch_plan
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import ccxt_market_poller as poller
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools import watch_sources
    from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.text_feeds import announcements as feeds

    bad = 0
    for exchange in cfg.exchanges():
        try:
            markets = poller._init_exchange(exchange).fetch_markets()
            kinds = [m.get("type") for m in markets]
            print(f"  ok    {exchange:12} spot {kinds.count('spot'):5}  swap {kinds.count('swap'):5}")
        except Exception as exc:  # noqa: BLE001 - this command's whole job is to report it
            bad += 1
            print(f"  FAIL  {exchange:12} {type(exc).__name__}: {str(exc)[:90]}")
    for name, kind, exchange in watch_plan.sources():
        try:
            if kind == "golden":
                result = watch_sources.check_golden(exchange, cfg.golden_cfg()[exchange])
                if not result["ok"]:
                    raise ValueError(result["error"])
                count = "article parses as checked"
            elif kind.startswith("announcement_"):
                count = f"{len(feeds.fetch(exchange, kind.split('_', 1)[1]))} entries"
            else:
                count = f"{len(watch_sources._STATE[kind](exchange))} entries"
            print(f"  ok    {name:42} {count}")
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print(f"  FAIL  {name:42} {type(exc).__name__}: {str(exc)[:80]}")
    print(f"[A015] doctor --live: {bad} unreachable")
    return 1 if bad else 0


def _safe_console() -> None:
    """Exchange titles carry characters a cp1252 Windows console cannot encode; replace, never crash."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")


def main(argv=None) -> int:
    _safe_console()
    parser = argparse.ArgumentParser(prog="a015", description="A015 Exchange Listing/Delisting Intelligence")
    sub = parser.add_subparsers(dest="command", required=True)
    doc_p = sub.add_parser("doctor", help="Validate config + evidence gating")
    doc_p.add_argument("--live", action="store_true", help="also reach every exchange and source (network)")
    ev_p = sub.add_parser("events", help="Upcoming and recent events on every exchange (from saved state)")
    ev_p.add_argument("--days", type=float, default=7, help="how far back 'recent' goes")
    ev_p.add_argument("--exchange")
    ev_p.add_argument("--coin")
    ev_p.add_argument("--limit", type=int, default=40, help="rows per section")
    ev_p.add_argument("--mine", action="store_true", help="only coins T01 trades/holds and A005 follows")
    ev_p.add_argument("--market-dir", help="where watchlist.json and live.json are (default <repo>/data/market)")
    ev_p.add_argument("--coins", help="comma-separated base assets, e.g. BTC,ETH")
    eva_p = sub.add_parser("evaluate", help="Error rate of announced Binance delistings (network)")
    eva_p.add_argument("--pages", type=int, default=8)
    lis_p = sub.add_parser("listen", help="Live Gate announcements over WebSocket (needs network)")
    lis_p.add_argument("--seconds", type=float, help="stop after this long (default: run until stopped)")
    fo_p = sub.add_parser("follow", help="Which exchange delists first? (past notices, network)")
    fo_p.add_argument("--pages", type=int, default=20)
    fo_p.add_argument("--refresh", action="store_true")
    bd_p = sub.add_parser("board", help="Coins with several independent signs of trouble")
    bd_p.add_argument("--min", type=int, default=board.MIN_FAMILIES, dest="min_families")
    bd_p.add_argument("--exchange", help="only coins that trade on this exchange")
    bd_p.add_argument("--check", action="store_true", help="did the board lead Binance delistings? (needs weeks of history)")
    where_p = sub.add_parser("where", help="Which exchanges trade a coin (from saved snapshots)")
    where_p.add_argument("token")
    sub.add_parser("demo", help="Offline mock detector pipeline")
    poll_p = sub.add_parser("poll", help="Live poll (needs ccxt + network)")
    poll_p.add_argument("--limit", type=int, default=2)
    poll_p.add_argument("--exchange", action="append", help="exchange id (repeatable); overrides --limit")
    poll_p.add_argument("--partial-ok", action="store_true",
                        help="exit 0 if at least one exchange succeeded (the supervisor uses this)")
    watch_p = sub.add_parser("watch", help="Announcements, schedules, risk tags, wallets (needs network)")
    watch_p.add_argument("--kind", choices=["announcement_delisting", "announcement_listing", "schedule",
                                            "listing_schedule", "risk_tag", "wallet", "maintenance"])
    watch_p.add_argument("--partial-ok", action="store_true", help="exit 0 if at least one source succeeded")
    watch_p.add_argument("--skip-announcements", action="store_true", help="leave announcements to `fast`")
    sub.add_parser("fast", help="Announcement lists only; exit 10 when there is news (network)")
    out_p = sub.add_parser("outcomes", help="Price after events: update | backfill | report")
    out_p.add_argument("action", choices=["update", "backfill", "report", "liquidity"])
    out_p.add_argument("--pages", type=int, default=5, help="backfill: Binance announcement pages (20 each)")
    out_p.add_argument("--listing", action="store_true", help="backfill listings (measured from the open) instead")
    pend_p = sub.add_parser("pending", help="Announced-but-not-yet-listed (needs network)")
    pend_p.add_argument("--stale-days", type=float, default=3.0)
    pend_p.add_argument("--source", action="append", help="okx | binance (repeatable; default: all)")
    args = parser.parse_args(argv)
    if args.command == "doctor":
        return max(doctor(), doctor_live()) if args.live else doctor()
    if args.command == "follow":
        return follow_cmd(args.pages, args.refresh)
    if args.command == "board":
        return board_cmd(args.min_families, args.exchange, args.check)
    if args.command == "events":
        return events_cmd(args.days, args.exchange, args.coin, args.limit, args.mine, args.market_dir, args.coins)
    if args.command == "evaluate":
        return evaluate_cmd(args.pages)
    if args.command == "listen":
        return listen_cmd(args.seconds)
    if args.command == "where":
        return where_cmd(args.token)
    if args.command == "demo":
        return demo()
    if args.command == "poll":
        return poll(None if args.exchange else args.limit, args.exchange, args.partial_ok)
    if args.command == "watch":
        return watch(args.kind, args.partial_ok, args.skip_announcements)
    if args.command == "fast":
        return fast()
    if args.command == "outcomes":
        return outcomes_cmd(args.action, args.pages, args.listing)
    if args.command == "pending":
        return pending(args.stale_days, args.source)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
