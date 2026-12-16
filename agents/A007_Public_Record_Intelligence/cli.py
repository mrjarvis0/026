"""A007 CLI. Run from the repo root:

    python -m agents.A007_Public_Record_Intelligence.cli doctor
    python -m agents.A007_Public_Record_Intelligence.cli demo
    python -m agents.A007_Public_Record_Intelligence.cli poll                  # today's publish
    python -m agents.A007_Public_Record_Intelligence.cli poll --year 2026      # one event year
    python -m agents.A007_Public_Record_Intelligence.cli findings [--ticker NVDA]
    python -m agents.A007_Public_Record_Intelligence.cli coverage

`poll` isolates each dataset: one failing feed never stops the other, and a failed fetch
records NO coverage row -- otherwise the store would license the claim "we looked at this
window and found nothing", which is the false absence AGENTS.md §0 forbids.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from agents.A007_Public_Record_Intelligence.ingestion import dumps
from agents.A007_Public_Record_Intelligence.intelligence.cluster import run_all
from agents.A007_Public_Record_Intelligence.normalization.cleaner import (
    normalize_congress_row,
    normalize_insider_row,
)
from agents.A007_Public_Record_Intelligence.store.db import DEFAULT_DB, Store

MANIFEST = Path(__file__).resolve().parent / "agent.yaml"
EXPECTED_DETECTORS = {"DET-PUBREC-CLUSTER-01", "DET-PUBREC-CORRELATION-01"}

# dataset -> (normalizer, store method name)
PIPELINES = {
    "congress-trades": (normalize_congress_row, "add_congress"),
    "insider-transactions": (normalize_insider_row, "add_insiders"),
}


def load_manifest(path=MANIFEST) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}


# --- doctor ---------------------------------------------------------------------------

def doctor() -> int:
    """Check the declared contract against the code, not against itself."""
    m = load_manifest()
    detectors = {d["id"]: d for d in (m.get("evidence", {}).get("detectors") or [])}
    tools = set(m.get("tools") or [])
    checks = {
        "both detectors declared": EXPECTED_DETECTORS <= set(detectors),
        "every detector muted": all(d.get("maturity") == "implemented" for d in detectors.values()),
        "execution disabled": m.get("invariants", {}).get("execution_enabled") is False,
        "deviation only": m.get("invariants", {}).get("reports_deviation_only") is True,
        "coverage required for absence": m.get("evidence", {}).get("coverage_required_for_absence") is True,
        "fetch tool declared": "http.get" in tools,
        "datasets in scope only": set(dumps.DATASETS) == {"congress-trades", "insider-transactions"},
    }
    for name, ok in checks.items():
        print(f"[A007] {name:32s}: {'OK' if ok else 'FAIL'}")
    print(f"[A007] detectors                      : {sorted(detectors)}")
    print(f"[A007] datasets                       : {sorted(dumps.DATASETS)}")
    print("[A007] doctor:", "OK" if all(checks.values()) else "FAIL")
    return 0 if all(checks.values()) else 1


# --- poll -----------------------------------------------------------------------------

def poll(db_path: str = DEFAULT_DB, datasets=None, year: int | None = None, fetcher=None) -> int:
    """Fetch, normalize and store. Returns 1 if any dataset failed."""
    store = Store(db_path)
    failures = 0
    for dataset in (datasets or list(PIPELINES)):
        normalize, add = PIPELINES[dataset]
        try:
            raw, prov = dumps.fetch_dataset(dataset, year=year, fetcher=fetcher)
        except Exception as e:                            # isolate per dataset
            failures += 1
            print(f"[A007] {dataset}: FETCH FAILED ({type(e).__name__}: {e}) "
                  f"- no claim is possible for this window")
            continue
        rows = [normalize(r) for r in raw]
        stored = getattr(store, add)(rows)
        store.record_coverage(prov, rows=rows, stored=stored)
        no_ticker = sum(1 for r in rows if not r["ticker"])
        no_side = sum(1 for r in rows if not r["side"])
        review = sum(1 for r in rows if r["needs_review"])
        print(f"[A007] {dataset}: {prov['rows']} rows, {stored} new "
              f"| unusable: {no_ticker} without a symbol, {no_side} without a side, "
              f"{review} flagged for review by the publisher")
        print(f"[A007]   {prov['endpoint']} @ {prov['fetched_at']} sha256:{prov['response_hash'][:12]}")
    store.close()
    return 1 if failures else 0


# --- findings -------------------------------------------------------------------------

def findings(db_path: str = DEFAULT_DB, ticker: str | None = None, as_data: bool = False):
    store = Store(db_path)
    congress, insiders = store.congress(ticker=ticker), store.insiders(ticker=ticker)
    observed = {c["dataset"] for c in store.coverage()}
    results = run_all(congress, insiders)
    store.close()

    if as_data:
        return results

    if observed != set(PIPELINES):
        missing = sorted(set(PIPELINES) - observed)
        print(f"[A007] cannot be determined: {', '.join(missing)} has no observed window in this "
              f"store. Run `poll` first -- an unobserved dataset is not an empty one.")
        return 0

    for f in results:
        who = ", ".join(f.get("politicians") or f.get("congress_politicians") or [])
        extra = (f" + {f['insider_count']} insider(s): "
                 + ", ".join(f"{i['name']} ({i['sec_code']})" for i in f["insiders"][:4])
                 + (" ..." if f["insider_count"] > 4 else "")
                 if f["detector_id"] == "DET-PUBREC-CORRELATION-01" else "")
        print(f"[{f['detector_id']}] {f['ticker']} {f['side']}: {who}{extra}")
        print(f"    known_at={f['known_at'] or 'cannot be determined'} "
              f"alert_allowed={f['alert_allowed']} confidence={f['confidence']}")
        for url in f["evidence_urls"]:
            print(f"    source: {url}")
    print(f"[A007] {len(results)} finding(s) over {len(congress)} congressional and "
          f"{len(insiders)} insider rows; every one is muted pending a backtest.")
    return 0


def coverage(db_path: str = DEFAULT_DB) -> int:
    store = Store(db_path)
    rows = store.coverage()
    for c in rows:
        print(f"{c['fetched_at']} {c['dataset']:22s} year={c['year'] or 'latest':>6} "
              f"rows={c['rows_fetched']:>6} new={c['rows_stored']:>6} "
              f"no_symbol={c['rows_without_ticker']:>6} no_side={c['rows_without_side']:>6} "
              f"flagged={c['rows_needing_review']:>4}")
    print(f"[A007] {len(rows)} observed window(s); store: {store.counts()}")
    store.close()
    return 0


def demo() -> int:
    """The whole pipeline offline, on rows in the live feed's exact shape."""
    body = {"congress-trades": dumps.mock_congress_rows(), "insider-transactions": dumps.mock_insider_rows()}
    import json as _json
    rc = poll(db_path=":memory:", fetcher=lambda url: _json.dumps(
        body["congress-trades" if "congress" in url else "insider-transactions"]).encode())
    store = Store(":memory:")
    store.add_congress([normalize_congress_row(r) for r in body["congress-trades"]])
    store.add_insiders([normalize_insider_row(r) for r in body["insider-transactions"]])
    for f in run_all(store.congress(), store.insiders()):
        print(f"  [{f['detector_id']}] {f['ticker']} {f['side']} "
              f"known_at={f['known_at']} alert_allowed={f['alert_allowed']}")
    store.close()
    return rc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="a007")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    sub.add_parser("demo")
    p = sub.add_parser("poll", help="fetch the latest publish, or one event year with --year")
    p.add_argument("--datasets", nargs="*", default=None, choices=sorted(PIPELINES))
    p.add_argument("--year", type=int, default=None)
    p.add_argument("--db", default=DEFAULT_DB)
    f = sub.add_parser("findings")
    f.add_argument("--ticker", default=None)
    f.add_argument("--db", default=DEFAULT_DB)
    c = sub.add_parser("coverage")
    c.add_argument("--db", default=DEFAULT_DB)
    a = ap.parse_args(argv)
    if a.cmd == "poll":
        return poll(a.db, a.datasets, a.year)
    if a.cmd == "findings":
        return findings(a.db, a.ticker)
    if a.cmd == "coverage":
        return coverage(a.db)
    return {"doctor": doctor, "demo": demo}[a.cmd]()


if __name__ == "__main__":
    raise SystemExit(main())
