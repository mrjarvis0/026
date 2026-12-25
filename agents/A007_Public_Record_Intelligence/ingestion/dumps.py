"""Ingestion (layer: ingestion). Reads the public-record dumps over HTTPS.

Source S119 publishes every Market Trackers dataset as CC0 JSON on GitHub -- the same data
its MCP server reads, keyless and without an MCP client:

    <base>/congress/trades/latest.json            the newest ingestion day (bare JSON array)
    <base>/congress/trades/snapshot-<YYYY>.json.gz  one event year, gzipped

Hardened after `agents/A003_DeFi_Flow_Intelligence/sensors/http.py`: https only, single-host
allowlist that a redirect may not leave, dataset names from a fixed table (the name reaches a
URL path), size cap, timeout, throttle, bounded retry on 429/5xx. The fetcher is injectable so
the whole suite runs offline.

A failed or malformed fetch RAISES. It never returns an empty list: "the request failed" and
"nobody filed anything" are different facts, and only one of them licenses a claim
(AGENTS.md §0, coverage before absence).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Callable

Fetcher = Callable[[str], bytes]

BASE = "https://raw.githubusercontent.com/LuxAlgo/market-trackers-data/main/"
ALLOWED_HOSTS = frozenset({"raw.githubusercontent.com"})
SOURCE_ID = "S119"
UA = "026-A007/0.1 (read-only public-record research)"

# Only these datasets may be fetched. A007's scope is the insider / smart-money / public-record
# subset; COT, Fed communications, and bills belong to A006; wiki pageviews have no owner yet (see README).
DATASETS = {
    "congress-trades": "congress/trades",
    "insider-transactions": "insider/transactions",
}

MAX_BYTES = 128 * 1024 * 1024      # the insider 2026 shard is ~740 KB gz / ~17k rows; 128 MB is slack
TIMEOUT_S = 60
MIN_INTERVAL_S = 1.0               # one request a second to a public mirror
MAX_TRIES = 3
_last_call: dict[str, float] = {}


class UnsafeRequest(ValueError):
    """The URL or dataset name is not one A007 is allowed to fetch."""


class ResponseTooLarge(ValueError):
    """The body exceeded the size cap."""


class MalformedDump(ValueError):
    """The body parsed as JSON but is not the array of rows the dump format promises."""


def check_url(url: str) -> None:
    u = urllib.parse.urlsplit(url)
    if (u.scheme != "https" or u.hostname not in ALLOWED_HOSTS
            or u.username or u.password or u.port not in (None, 443)):
        raise UnsafeRequest(f"url not allowed: {u.scheme}://{u.hostname}")


def dataset_url(dataset: str, year: int | None = None) -> str:
    """The dump URL for a declared dataset. An undeclared name never reaches the network."""
    path = DATASETS.get(dataset)
    if path is None:
        raise UnsafeRequest(f"dataset not declared for A007: {dataset!r} "
                            f"(allowed: {sorted(DATASETS)})")
    if year is None:
        return f"{BASE}{path}/latest.json"
    if not isinstance(year, int) or not 1900 <= year <= 2100:
        raise UnsafeRequest(f"invalid year: {year!r}")
    return f"{BASE}{path}/snapshot-{year}.json.gz"


class _SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)                      # a redirect may not leave the allowlist
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _throttle(host: str) -> None:
    wait = MIN_INTERVAL_S - (time.monotonic() - _last_call.get(host, 0.0))
    if wait > 0:
        time.sleep(wait)
    _last_call[host] = time.monotonic()


def _urllib_fetch(url: str) -> bytes:
    opener = urllib.request.build_opener(_SameHostRedirect)
    host = urllib.parse.urlsplit(url).hostname
    for attempt in range(1, MAX_TRIES + 1):
        _throttle(host)
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        try:
            with opener.open(req, timeout=TIMEOUT_S) as r:
                return r.read(MAX_BYTES + 1)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < MAX_TRIES:
                try:
                    delay = min(float(e.headers.get("Retry-After", 2 ** attempt)), 30.0)
                except (TypeError, ValueError):
                    delay = 2.0 ** attempt
                time.sleep(delay)
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if attempt >= MAX_TRIES:
                raise
            time.sleep(2.0 ** attempt)
    raise RuntimeError("unreachable")


def fetch_dataset(dataset: str, year: int | None = None, fetcher: Fetcher | None = None,
                  max_bytes: int = MAX_BYTES) -> tuple[list[dict], dict]:
    """Return (rows, provenance). Raises on an unsafe URL, a network error, an oversized body,
    bad JSON, or a body that is not an array of rows."""
    url = dataset_url(dataset, year)
    check_url(url)
    body = (fetcher or _urllib_fetch)(url)
    if len(body) > max_bytes:
        raise ResponseTooLarge(f"{dataset}: response over {max_bytes} bytes")
    response_hash = hashlib.sha256(body).hexdigest()
    if url.endswith(".gz"):
        body = gzip.decompress(body)
    payload = json.loads(body)
    if not isinstance(payload, list):
        raise MalformedDump(f"{dataset}: expected an array of rows, got {type(payload).__name__} "
                            f"-- treating this as zero filings would be a false absence")
    rows = [r for r in payload if isinstance(r, dict)]
    prov = {
        "source_id": SOURCE_ID,
        "dataset": dataset,
        "year": year,
        "endpoint": url,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "response_hash": response_hash,
        "rows": len(rows),
        "rows_dropped": len(payload) - len(rows),
    }
    return rows, prov


def fetch_congress_trades(year: int | None = None, fetcher: Fetcher | None = None):
    return fetch_dataset("congress-trades", year=year, fetcher=fetcher)


def fetch_insider_trades(year: int | None = None, fetcher: Fetcher | None = None):
    return fetch_dataset("insider-transactions", year=year, fetcher=fetcher)


# --- offline fixtures -----------------------------------------------------------------
# Field-for-field the live shape (fetched 2026-12-12, trimmed). `demo` and the offline tests
# use these; a fixture in any other shape would hide exactly the drift that broke this agent.

def mock_congress_rows() -> list[dict]:
    def row(i, name, party, state, ticker, side, tx, filed, lo, hi):
        return {"id": f"senate:mock-{i}:0", "chamber": "senate", "rowIndex": 0,
                "member": {"name": name, "bioguideId": f"X{i:06d}", "party": party, "state": state},
                "filedAt": filed, "transactedAt": tx, "ticker": ticker,
                "assetDescription": f"{ticker or 'Unlisted asset'} - Common Stock",
                "assetType": "stock" if ticker else "bond", "side": side,
                "amountRange": {"min": lo, "max": hi, "text": f"${lo:,} - ${hi:,}"},
                "owner": "self",
                "provenance": {"source": "senate-efd", "sourceUrl": f"https://efdsearch.senate.gov/mock/{i}/",
                               "retrievedAt": "2026-09-08T02:38:36.448Z", "parser": "efd-ptr-html@1",
                               "confidence": 0.9, "needsReview": False}}
    return [
        row(1, "Member One", "Republican", "PA", "NVDA", "buy", "2026-09-01", "2026-09-10", 1000001, 5000000),
        row(2, "Member Two", "Democrat", "RI", "NVDA", "buy", "2026-09-02", "2026-09-11", 100001, 250000),
        row(3, "Member Three", "Democrat", "CA", "AAPL", "sell", "2026-09-05", "2026-09-12", 15001, 50000),
        row(4, "Member Four", "Republican", "TX", None, "buy", "2026-09-03", "2026-09-11", 50001, 100000),
    ]


def mock_insider_rows() -> list[dict]:
    def row(i, name, title, ticker, code, tx, filed, shares, price, derivative=False):
        return {"id": f"edgar:mock-{i}:0", "accessionNumber": f"000000000-26-{i:06d}", "formType": "4",
                "ticker": ticker, "issuerCik": "0001045810", "issuerName": "MOCK ISSUER INC",
                "insider": {"name": name, "cik": f"000{i:07d}", "title": title,
                            "isDirector": title == "Director", "isOfficer": title != "Director",
                            "isTenPctOwner": False},
                "transactedAt": tx, "filedAt": filed, "code": code,
                "acquiredDisposed": "A" if code in ("P", "A", "M") else "D",
                "securityTitle": "Common Stock", "shares": shares, "pricePerShare": price,
                "sharesOwnedAfter": shares * 10, "ownership": "D", "isDerivative": derivative,
                "provenance": {"source": "edgar", "sourceUrl": f"https://www.sec.gov/mock/{i}-index.htm",
                               "retrievedAt": "2026-09-05T02:39:14.934Z", "parser": "form-ownership-xml@1",
                               "confidence": 1, "needsReview": False}}
    return [
        row(1, "Insider One", "Director", "NVDA", "P", "2026-09-01", "2026-09-03", 5000, 448.2),
        row(2, "Insider Two", "CEO", "NVDA", "S", "2026-09-02", "2026-09-03", 10000, 450.5),
        # a grant and an option exercise: side-less, and no detector may read them as buying
        row(3, "Insider Three", "CFO", "NVDA", "A", "2026-09-02", "2026-09-04", 25000, 0.0),
        row(4, "Insider Four", "COO", "AAPL", "M", "2026-09-05", "2026-09-06", 8000, 1.5, True),
    ]
