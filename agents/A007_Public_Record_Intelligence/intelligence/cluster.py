"""Intelligence (layer: intelligence). Two muted detectors over the normalized store.

Both sit at `maturity: implemented` (AGENTS.md §10): they may record, never alert, until a
backtest against a labelled window measures their error rate. Every finding therefore carries
`alert_allowed: False` and `confidence: "withheld"`.

What a finding is allowed to say is deliberately narrow:

* Only rows with a **disclosed symbol** participate. 93% of live congressional rows name none;
  grouping them under a null key would manufacture clusters out of unrelated bonds and funds.
* Only rows with a **canonical side** participate. 69% of live insider rows have no side -- a
  grant, option exercise, tax withholding or gift is not a decision to buy or sell
  (`normalization/cleaner.SEC_CODE_SIDE`).
* Rows the publisher flagged `needsReview` are **not evidence**: its own parser does not vouch
  for them.
* `known_at` is the date the LAST piece of evidence became public. Windows are built on
  transaction dates, but a congressional trade is only public at its filing date -- up to ~45
  days later -- so a consumer acting before `known_at` would be acting on hindsight.
"""
from collections import defaultdict
from datetime import datetime

CLUSTER_DETECTOR = "DET-PUBREC-CLUSTER-01"
CORRELATION_DETECTOR = "DET-PUBREC-CORRELATION-01"


def _known_at(filing_dates):
    """The date the last piece of evidence became public, or None if any is missing
    ("cannot be determined" outranks a guess)."""
    dates = list(filing_dates)
    if not dates or any(not d for d in dates):
        return None
    return max(dates)


def _day(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d")
    except (ValueError, TypeError):
        return None


def _usable(row):
    """A row may back a finding only with a symbol, a stated side, a parseable transaction date
    and the publisher's own confidence in it."""
    return bool(row.get("ticker")) and bool(row.get("side")) \
        and not row.get("needs_review") and _day(row.get("transaction_date")) is not None


def _base(detector_id, rows):
    return {"detector_id": detector_id,
            "alert_allowed": False,                 # maturity: implemented -> muted
            "confidence": "withheld",               # no backtest has measured this detector
            "known_at": _known_at(r.get("filing_date") for r in rows),
            "evidence_ids": sorted(r["id"] for r in rows),
            "evidence_urls": sorted({r["source_url"] for r in rows if r.get("source_url")})}


def _windows(trades, window_days, min_members):
    """Maximal groups of congressional trades sharing a symbol, a side and a rolling window.

    `min_members` counts DISTINCT filers, not rows: one member's multi-line filing is one
    person's decision, however many lines it occupies. A window contained in a wider one is
    the same event and is dropped.
    """
    by_group = defaultdict(list)
    for t in trades:
        by_group[(t["ticker"], t["side"])].append(t)

    candidates = []
    for (ticker, side), rows in by_group.items():
        dated = sorted(((_day(r["transaction_date"]), r) for r in rows), key=lambda p: p[0])
        for i in range(len(dated)):
            start = dated[i][0]
            window = [r for d, r in dated[i:] if (d - start).days <= window_days]
            members = {r["politician"] for r in window if r.get("politician")}
            if len(members) < min_members:
                continue
            candidates.append({"ticker": ticker, "side": side, "politicians": sorted(members),
                               "member_count": len(members), "trade_count": len(window),
                               "window_start": window[0]["transaction_date"],
                               "window_end": window[-1]["transaction_date"], "rows": window})

    kept = []
    for c in candidates:
        ids = {r["id"] for r in c["rows"]}
        if any(ids < {r["id"] for r in other["rows"]} for other in candidates if other is not c):
            continue
        if any(ids == {r["id"] for r in k["rows"]} for k in kept):
            continue
        kept.append(c)
    return kept


def detect_congress_clusters(trades, window_days=7, min_members=2):
    """Several DIFFERENT members of Congress trading one symbol in one direction inside a
    rolling window."""
    out = []
    for c in _windows([t for t in trades if _usable(t)], window_days, min_members):
        rows = c.pop("rows")
        out.append({**_base(CLUSTER_DETECTOR, rows), **c})
    return out


def detect_congress_insider_correlation(congress_trades, insider_trades, window_days=7):
    """A congressional trade and corporate insiders' open-market trades on the same symbol, in
    the same direction, within a window of each other.

    One finding per congressional window, NOT per insider. Measured on real data (2026-12-12),
    anchoring on the insider turned a single congressional sale of PG beside ten routine P&G
    executive sales into ten findings, each naming one executive -- which reads as ten
    independent corroborations of one trade. It is one convergence containing ten insiders, and
    the count is itself the fact: a large issuer always has executives selling, so breadth here
    is closer to a base rate than to a signal. The congressional side is the rare event (152
    rows in 2026 against 17,459 insider rows), so it anchors the finding.
    """
    insiders = [t for t in insider_trades if _usable(t)]
    by_group = defaultdict(list)
    for t in insiders:
        by_group[(t["ticker"], t["side"])].append(t)

    out = []
    for group in _windows([t for t in congress_trades if _usable(t)], window_days, min_members=1):
        c_days = [_day(r["transaction_date"]) for r in group["rows"]]
        matched = [i for i in by_group.get((group["ticker"], group["side"]), ())
                   if any(abs((_day(i["transaction_date"]) - d).days) <= window_days for d in c_days)]
        if not matched:
            continue
        rows = group["rows"] + matched
        out.append({
            **_base(CORRELATION_DETECTOR, rows),
            "ticker": group["ticker"],
            "side": group["side"],
            "window_start": group["window_start"],
            "window_end": group["window_end"],
            "congress_politicians": group["politicians"],
            "congress_trade_dates": sorted({r["transaction_date"] for r in group["rows"]}),
            "insider_count": len(matched),
            "insiders": [{"name": i.get("insider_name"), "title": i.get("insider_title"),
                          "sec_code": i.get("sec_code"), "trade_date": i["transaction_date"],
                          "is_derivative": bool(i.get("is_derivative"))}
                         for i in sorted(matched, key=lambda r: (r["transaction_date"], r["id"]))],
        })
    return out


def run_all(congress_trades, insider_trades, window_days=7, min_members=2):
    """Both detectors over the same rows, newest-evidence-first."""
    return (detect_congress_clusters(congress_trades, window_days, min_members)
            + detect_congress_insider_correlation(congress_trades, insider_trades, window_days))
