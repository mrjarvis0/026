"""Live public-record feed: shape, side semantics, coverage. Each test names the defect it guards.

Run: pytest agents/A007_Public_Record_Intelligence/tests -q

The rows here are the REAL dump shape (LuxAlgo market-trackers-data, CC0), copied from a live
fetch on 2026-12-12 and trimmed. A fixture in the mock shape would prove nothing: the whole
defect class this file guards is "normalizer written against the mock, never against the feed".
"""
import pytest

from agents.A007_Public_Record_Intelligence.normalization.cleaner import (
    congress_side,
    insider_side,
    normalize_congress_row,
    normalize_insider_row,
)

# --- real feed rows (trimmed, field names verbatim) -----------------------------------

CONGRESS_ROW = {
    "id": "senate:f8d003c0-ca1e-4c39-9d66-632d220180e1:1",
    "chamber": "senate",
    "member": {"name": "Sheldon Whitehouse", "bioguideId": "W000802", "party": "Democrat", "state": "RI"},
    "filedAt": "2026-09-02",
    "transactedAt": "2026-08-13",
    "ticker": "NVDA",
    "assetDescription": "NVIDIA Corporation - Common Stock",
    "assetType": "stock",
    "side": "sell",
    "amountRange": {"min": 15001, "max": 50000, "text": "$15,001 - $50,000"},
    "owner": "self",
    "provenance": {"source": "senate-efd",
                   "sourceUrl": "https://efdsearch.senate.gov/search/view/ptr/f8d003c0/",
                   "retrievedAt": "2026-09-08T02:38:37.383Z",
                   "parser": "efd-ptr-html@1", "confidence": 0.9, "needsReview": False},
}

INSIDER_ROW = {
    "id": "edgar:0000007536-26-000137:0",
    "accessionNumber": "0000007536-26-000137",
    "formType": "4",
    "ticker": "NVDA",
    "issuerCik": "0001045810",
    "issuerName": "NVIDIA CORP",
    "insider": {"name": "Stevens Mark A", "cik": "0001870985", "title": "Director",
                "isDirector": True, "isOfficer": False, "isTenPctOwner": False},
    "transactedAt": "2026-09-01",
    "filedAt": "2026-09-03",
    "code": "P",
    "acquiredDisposed": "A",
    "securityTitle": "Common Stock",
    "shares": 5000,
    "pricePerShare": 448.2,
    "sharesOwnedAfter": 105000,
    "ownership": "D",
    "isDerivative": False,
    "provenance": {"source": "edgar",
                   "sourceUrl": "https://www.sec.gov/Archives/edgar/data/7536/0000007536-26-000137-index.htm",
                   "retrievedAt": "2026-09-05T02:39:14.934Z",
                   "parser": "form-ownership-xml@1", "confidence": 1, "needsReview": False},
}


# --- side semantics: the heart of this agent's honesty --------------------------------

def test_open_market_purchase_and_sale_are_the_only_insider_sides():
    assert insider_side("P") == "buy"
    assert insider_side("S") == "sell"


@pytest.mark.parametrize("code", ["A", "M", "F", "G", "D", "J", "C"])
def test_non_discretionary_insider_codes_have_no_side(code):
    """A grant (A), option exercise (M), tax withholding (F), gift (G), disposition to the
    issuer (D), conversion (C) and 'other' (J) are not a decision to buy or sell. Mapping any
    of them to a side would invent a trade the filing does not report. 27% of live rows carry
    no code at all; they are side-less too."""
    assert insider_side(code) is None


def test_missing_insider_code_has_no_side():
    assert insider_side(None) is None
    assert insider_side("") is None


def test_congress_sides_are_normalized_to_the_same_vocabulary():
    # regression: the detector compared congress "Purchase" to insider "Purchase" by string
    # equality; the live feed says "buy" on one side and "P" on the other, so it never matched.
    assert congress_side("buy") == "buy"
    assert congress_side("sell") == "sell"
    assert congress_side("exchange") is None
    assert congress_side(None) is None


def test_a_congress_buy_and_an_insider_purchase_share_one_side_value():
    assert normalize_congress_row({**CONGRESS_ROW, "side": "buy"})["side"] == \
           normalize_insider_row({**INSIDER_ROW, "code": "P"})["side"] == "buy"


# --- real-shape normalization ---------------------------------------------------------

def test_congress_row_is_read_from_the_feeds_own_field_names():
    # regression: the normalizer read politician/transaction_date/amount from the mock shape,
    # so every live row normalized to None.
    n = normalize_congress_row(CONGRESS_ROW)
    assert n["politician"] == "Sheldon Whitehouse"
    assert n["ticker"] == "NVDA"
    assert n["transaction_date"] == "2026-08-13"
    assert n["filing_date"] == "2026-09-02"
    assert n["side"] == "sell"
    assert (n["amount_min"], n["amount_max"]) == (15001, 50000)
    assert n["asset_type"] == "stock"
    assert n["party"] == "Democrat"


def test_insider_row_is_read_from_the_feeds_own_field_names():
    n = normalize_insider_row(INSIDER_ROW)
    assert n["insider_name"] == "Stevens Mark A"
    assert n["insider_title"] == "Director"
    assert n["ticker"] == "NVDA"
    assert n["transaction_date"] == "2026-09-01"
    assert n["side"] == "buy"
    assert n["sec_code"] == "P"
    assert n["shares"] == 5000
    assert n["price"] == 448.2
    assert n["form_type"] == "4"


def test_amount_range_is_taken_from_the_numbers_not_the_display_text():
    """The feed gives min/max as integers AND a text label. Parsing the label would reintroduce
    the locale/format guessing the publisher already did for us."""
    row = {**CONGRESS_ROW, "amountRange": {"min": 1000001, "max": 5000000, "text": "garbage"}}
    n = normalize_congress_row(row)
    assert (n["amount_min"], n["amount_max"]) == (1000001, 5000000)


def test_a_row_with_no_amount_range_reports_unknown_not_zero():
    # regression: parse_amount returned (0, 0) on failure, so "amount not disclosed" and
    # "$0 traded" became the same record.
    n = normalize_congress_row({**CONGRESS_ROW, "amountRange": None})
    assert n["amount_min"] is None and n["amount_max"] is None


# --- provenance must survive normalization -------------------------------------------

def test_every_normalized_row_keeps_its_primary_source_receipt():
    for n in (normalize_congress_row(CONGRESS_ROW), normalize_insider_row(INSIDER_ROW)):
        assert n["source_url"].startswith("https://")
        assert n["needs_review"] is False
        assert n["source_confidence"] in (0.9, 1)


def test_a_row_the_publisher_flagged_for_review_is_marked_not_silently_trusted():
    row = {**CONGRESS_ROW, "provenance": {**CONGRESS_ROW["provenance"], "needsReview": True}}
    assert normalize_congress_row(row)["needs_review"] is True


def test_a_row_with_no_provenance_block_is_not_given_a_fake_source():
    n = normalize_congress_row({k: v for k, v in CONGRESS_ROW.items() if k != "provenance"})
    assert n["source_url"] is None
    assert n["source_confidence"] is None


# --- ticker honesty -------------------------------------------------------------------

def test_a_trade_with_no_disclosed_symbol_keeps_a_null_ticker():
    """93% of live congressional rows name no trading symbol (bonds, funds, notes). Upper-casing
    "" into "" and storing it would make them look like one phantom ticker."""
    row = {**CONGRESS_ROW, "ticker": None}
    assert normalize_congress_row(row)["ticker"] is None


# --- idempotency, preserved from the mock-era suite ----------------------------------

def test_same_live_trade_gets_the_same_id_on_a_rerun():
    assert normalize_congress_row(CONGRESS_ROW)["id"] == normalize_congress_row(dict(CONGRESS_ROW))["id"]


def test_the_feeds_own_row_id_is_what_makes_a_row_unique():
    """The publisher already keys every row (chamber:docId:rowIndex, accession:index). Hashing
    our own fields instead would merge two genuinely distinct lines of one filing."""
    a = normalize_congress_row(CONGRESS_ROW)
    b = normalize_congress_row({**CONGRESS_ROW, "id": "senate:f8d003c0:2", "rowIndex": 2})
    assert a["id"] != b["id"]
