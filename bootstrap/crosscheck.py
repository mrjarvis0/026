"""A015 events beside what A002 and A001 saw before them.   python -m bootstrap.crosscheck [--onchain]

Platform side and read-only: no agent reads another. Each half keeps its own provenance and no confidence
is combined (AGENTS.md section 4) — a hypothesis for a human, not a verdict. "No mention" is only claimed
when A002 collected items in the window; an on-chain count only when A001 ingested most of the window's
blocks.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from agents.A015_Exchange_Listing_Delisting_Intelligence.core import event_log

A002_DB = Path(__file__).resolve().parents[1] / "agents" / "A002_News_Intelligence" / "data" / "processed" / "a002.db"
A001_DB = Path(__file__).resolve().parents[1] / "agents" / "A001_Blockchain_Intelligence" / "data" / "a001.db"
MIN_BLOCK_COVERAGE = 0.5
ETH_BLOCK_S = 12
KINDS = {"DELISTING_ANNOUNCED", "DELISTING", "DELISTING_SCHEDULED", "RISK_TAG_CHANGED", "LISTING_ANNOUNCED",
         "NEW_LISTING"}


def _events(log_dir: Path, since: datetime) -> list[dict]:
    out, seen = [], set()
    for path in sorted(log_dir.glob("*.json")):
        try:
            reports = json.loads(path.read_text(encoding="utf-8"))
            for report in reports:
                at = datetime.fromisoformat(report.get("announced_at") or report.get("observed_at")
                                            or report["detected_at"])
                base = report.get("base") or str(report.get("symbol", "")).split("/")[0]
                key = (report.get("event_type"), report.get("exchange"), base)
                if report.get("event_type") in KINDS and at >= since and len(base) >= 3 and key not in seen:
                    seen.add(key)
                    out.append({**report, "base": base, "at": at})
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return out


def correlate(*, log_dir: Path | None = None, db: Path | None = None, days: int = 7,
              now: datetime | None = None) -> list[dict]:
    """One finding per recent A015 event: its A002 mentions in the ``days`` before it, or why none."""
    now = now or datetime.now(timezone.utc)
    events = _events(Path(log_dir or event_log.EVENT_LOG_DIR), now - timedelta(days=days))
    db = Path(db or A002_DB)
    if not db.is_file():
        return [{"event": e, "mentions": [], "observed": False} for e in events]
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        findings = []
        for event in events:
            start, end = (event["at"] - timedelta(days=days)).isoformat(), event["at"].isoformat()
            rows = connection.execute(
                "SELECT title, url, source, fetched_at FROM items WHERE fetched_at BETWEEN ? AND ?",
                (start, end)).fetchall()
            word = re.compile(rf"(?<![A-Za-z0-9])\$?{re.escape(event['base'])}(?![A-Za-z0-9])")
            mentions = [{"title": t, "url": u, "source": s, "fetched_at": f}
                        for t, u, s, f in rows if t and word.search(t)]
            findings.append({"event": event, "mentions": mentions, "observed": bool(rows)})
        return findings
    finally:
        connection.close()


def onchain(event: dict, *, contracts: dict[str, str], db: Path | None = None, hours: float = 24) -> dict:
    """Transfers of the asset's Ethereum token into and out of exchange-labelled addresses in the ``hours``
    before the event. ``observed`` is False, with the reason, whenever that cannot honestly be counted."""
    contract = contracts.get(str(event["base"]).upper())
    if not contract:
        return {"observed": False, "why": "no Ethereum contract known"}
    db = Path(db or A001_DB)
    if not db.is_file():
        return {"observed": False, "why": "no A001 database"}
    start, end = (event["at"] - timedelta(hours=hours)).isoformat(), event["at"].isoformat()
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        window = "chain = 'ethereum' AND canonical = 1 AND timestamp BETWEEN ? AND ?"
        blocks = connection.execute(f"SELECT COUNT(*) FROM blocks WHERE {window}", (start, end)).fetchone()[0]
        coverage = round(min(1.0, blocks / (hours * 3600 / ETH_BLOCK_S)), 4)
        if coverage < MIN_BLOCK_COVERAGE:
            return {"observed": False, "coverage": coverage,
                    "why": f"A001 ingested {coverage:.1%} of the window's blocks"}
        counts = {}
        for name, side in (("to_exchange", "to_address"), ("from_exchange", "from_address")):
            counts[name] = connection.execute(
                f"SELECT COUNT(*) FROM token_transfers WHERE token = ? AND block_key IN "
                f"(SELECT key FROM blocks WHERE {window}) AND {side} IN "
                f"(SELECT address FROM labels WHERE category = 'exchange')",
                (contract.lower(), start, end)).fetchone()[0]
        return {"observed": True, "coverage": coverage, "contract": contract.lower(), **counts,
                "labels": "exchange labels are unverified third-party lists"}
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bootstrap.crosscheck")
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--onchain", action="store_true",
                        help="also count A001 exchange transfers 24 h before each event (reads token addresses online)")
    args = parser.parse_args(argv)
    findings = correlate(days=args.days)
    contracts = {}
    if args.onchain:
        from agents.A015_Exchange_Listing_Delisting_Intelligence.tools.sources import exchange_state
        contracts = exchange_state.ethereum_contracts()
    for finding in findings:
        event = finding["event"]
        head = f"{event['at']:%Y-%m-%d %H:%M} {event['exchange']:8} {event['event_type']:22} {event['base']}"
        if finding["mentions"]:
            print(f"{head}: {len(finding['mentions'])} A002 title(s) before it")
            for m in finding["mentions"][:3]:
                print(f"      [{m['source']}] {str(m['title'])[:100].encode('ascii', 'replace').decode()}")
        else:
            print(f"{head}: " + ("no A002 title mentions it" if finding["observed"]
                                 else "not observed (A002 collected nothing in that window)"))
    if args.onchain:
        unseen: dict[str, int] = {}
        for finding in findings:
            result = onchain(finding["event"], contracts=contracts)
            if result["observed"]:
                print(f"on-chain {finding['event']['base']}: {result['to_exchange']} transfer(s) to exchanges, "
                      f"{result['from_exchange']} from (A001 coverage {result['coverage']:.0%})")
            else:
                why = "A001 did not ingest enough of the window" if "coverage" in result else result["why"]
                unseen[why] = unseen.get(why, 0) + 1
        for why, count in unseen.items():
            print(f"on-chain not observed for {count} event(s): {why}")
    print(f"[crosscheck] {len(findings)} event(s); correlation is a hypothesis, not a verdict")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
