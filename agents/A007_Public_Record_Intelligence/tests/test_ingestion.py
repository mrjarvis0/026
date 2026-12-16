"""Live dump ingestion. Each test names the defect it guards.

The dumps are the same CC0 public-record data the LuxAlgo MCP server reads, fetched directly
over HTTPS (no key, no MCP client). Every test here runs offline through an injected fetcher.
"""
import gzip
import json
import urllib.error

import pytest

from agents.A007_Public_Record_Intelligence.ingestion import dumps

ROWS = [{"id": "senate:abc:0", "ticker": "NVDA", "side": "buy"}]


def _fetcher(body):
    return lambda url: body


# --- URL safety -----------------------------------------------------------------------

@pytest.mark.parametrize("url", [
    "http://raw.githubusercontent.com/x",                    # not https
    "https://evil.example.com/LuxAlgo/x.json",               # host not on the allowlist
    "https://user:pw@raw.githubusercontent.com/x",           # credentials in the url
])
def test_an_unsafe_url_is_refused_before_any_request(url):
    with pytest.raises(dumps.UnsafeRequest):
        dumps.check_url(url)


def test_an_unknown_dataset_name_is_refused():
    """The dataset name reaches a URL path. Only the names A007 declares may be fetched, so a
    caller cannot steer the fetch at an arbitrary file."""
    with pytest.raises(dumps.UnsafeRequest):
        dumps.fetch_dataset("../../../etc/passwd", fetcher=_fetcher(b"[]"))


# --- parsing --------------------------------------------------------------------------

def test_a_latest_dump_is_a_bare_json_array():
    rows, prov = dumps.fetch_dataset("congress-trades", fetcher=_fetcher(json.dumps(ROWS).encode()))
    assert rows == ROWS
    assert prov["dataset"] == "congress-trades"
    assert prov["endpoint"].endswith("congress/trades/latest.json")


def test_a_year_shard_is_gzipped_and_gets_decompressed():
    body = gzip.compress(json.dumps(ROWS).encode())
    rows, prov = dumps.fetch_dataset("congress-trades", year=2026, fetcher=_fetcher(body))
    assert rows == ROWS
    assert prov["endpoint"].endswith("snapshot-2026.json.gz")


def test_provenance_records_what_was_fetched_and_what_came_back():
    rows, prov = dumps.fetch_dataset("insider-transactions", fetcher=_fetcher(json.dumps(ROWS).encode()))
    assert prov["rows"] == 1
    assert len(prov["response_hash"]) == 64              # sha256 hex
    assert prov["fetched_at"].endswith("+00:00") or prov["fetched_at"].endswith("Z")
    assert prov["source_id"] == "S119"


# --- a failed fetch must never look like "nothing was filed" --------------------------

def test_a_network_error_is_raised_not_swallowed_into_zero_rows():
    # regression: the old client returned [] for the unimplemented live path, which is
    # indistinguishable from "no trades were filed" and breaks coverage_required_for_absence.
    def boom(url):
        raise urllib.error.URLError("dns is down")

    with pytest.raises(urllib.error.URLError):
        dumps.fetch_dataset("congress-trades", fetcher=boom)


def test_a_body_that_is_not_an_array_is_an_error_not_an_empty_day():
    """GitHub serves a 404 page or a rate-limit JSON object with a 200 in some proxy setups.
    Reading that as zero rows would publish a false "no filings" day."""
    with pytest.raises(dumps.MalformedDump):
        dumps.fetch_dataset("congress-trades", fetcher=_fetcher(b'{"message":"rate limited"}'))


def test_invalid_json_is_an_error():
    with pytest.raises(ValueError):
        dumps.fetch_dataset("congress-trades", fetcher=_fetcher(b"<html>not json</html>"))


def test_an_oversized_response_is_refused():
    big = json.dumps([{"x": "y" * 1000}] * 100).encode()
    with pytest.raises(dumps.ResponseTooLarge):
        dumps.fetch_dataset("congress-trades", fetcher=_fetcher(big), max_bytes=100)


# --- the offline fixture must look like production ------------------------------------

def test_the_mock_rows_carry_the_same_field_names_as_the_live_feed():
    """A fixture in a hand-invented shape is what let the normalizer drift from the feed for
    three months. The mock is the feed's shape or it is not a mock."""
    congress = dumps.mock_congress_rows()
    insider = dumps.mock_insider_rows()
    assert {"member", "transactedAt", "filedAt", "side", "amountRange", "provenance"} <= set(congress[0])
    assert {"insider", "transactedAt", "filedAt", "code", "shares", "provenance"} <= set(insider[0])
    assert congress[0]["member"]["name"] and insider[0]["insider"]["name"]
