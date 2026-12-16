"""Store + coverage. Each test names the defect it guards."""
from agents.A007_Public_Record_Intelligence.ingestion import dumps
from agents.A007_Public_Record_Intelligence.normalization.cleaner import (
    normalize_congress_row,
    normalize_insider_row,
)
from agents.A007_Public_Record_Intelligence.store.db import Store


def _rows():
    return ([normalize_congress_row(r) for r in dumps.mock_congress_rows()],
            [normalize_insider_row(r) for r in dumps.mock_insider_rows()])


def test_rows_come_back_as_dicts_not_positional_tuples():
    """regression: callers mapped row[5] -> transaction_type by hand, so adding a column
    silently re-pointed every field. Detectors read the store's dicts directly."""
    congress, _ = _rows()
    s = Store(":memory:")
    s.add_congress(congress)
    [first] = [r for r in s.congress(ticker="AAPL")]
    assert first["politician"] == "Member Three"
    assert first["side"] == "sell"


def test_rerunning_the_same_fetch_does_not_duplicate_rows():
    congress, insiders = _rows()
    s = Store(":memory:")
    for _ in range(2):                                 # two scheduled polls over the same day
        s.add_congress(congress)
        s.add_insiders(insiders)
    assert len(s.congress()) == len(congress)
    assert len(s.insiders()) == len(insiders)


def test_add_reports_how_many_rows_were_new():
    congress, _ = _rows()
    s = Store(":memory:")
    assert s.add_congress(congress) == len(congress)
    assert s.add_congress(congress) == 0               # nothing new on the second poll


def test_a_null_ticker_survives_the_round_trip_as_null():
    congress, _ = _rows()
    s = Store(":memory:")
    s.add_congress(congress)
    assert sum(1 for r in s.congress() if r["ticker"] is None) == 1


def test_a_side_the_feed_did_not_state_is_stored_as_null_not_as_a_guess():
    _, insiders = _rows()
    s = Store(":memory:")
    s.add_insiders(insiders)
    sides = {r["sec_code"]: r["side"] for r in s.insiders()}
    assert sides["P"] == "buy" and sides["S"] == "sell"
    assert sides["A"] is None and sides["M"] is None    # grant, option exercise


def test_filtering_by_ticker_is_exact_and_case_insensitive():
    congress, _ = _rows()
    s = Store(":memory:")
    s.add_congress(congress)
    assert len(s.congress(ticker="nvda")) == 2


# --- coverage: what licenses an absence claim ----------------------------------------

def test_a_fetch_is_recorded_so_absence_can_be_backed():
    """coverage_required_for_absence: "no cluster this week" is only a claim if we can show the
    window was observed. Without a coverage row the right answer is "cannot be determined"."""
    congress, _ = _rows()
    s = Store(":memory:")
    _, prov = dumps.fetch_dataset("congress-trades", fetcher=lambda u: b"[]")
    s.record_coverage(prov, rows=congress, stored=len(congress))
    [cov] = s.coverage()
    assert cov["dataset"] == "congress-trades"
    assert cov["endpoint"].endswith("latest.json")
    assert cov["rows_stored"] == len(congress)
    assert len(cov["response_hash"]) == 64


def test_coverage_counts_the_rows_a_detector_had_to_discard():
    """The discards are the story: if 93% of rows carry no symbol, a quiet week means almost
    nothing. Counting them keeps that visible instead of hiding it in a detector."""
    congress, _ = _rows()
    s = Store(":memory:")
    _, prov = dumps.fetch_dataset("congress-trades", fetcher=lambda u: b"[]")
    s.record_coverage(prov, rows=congress, stored=len(congress))
    [cov] = s.coverage()
    assert cov["rows_without_ticker"] == 1
    assert cov["rows_without_side"] == 0
    assert cov["rows_needing_review"] == 0


def test_an_unobserved_dataset_has_no_coverage_row():
    s = Store(":memory:")
    assert s.coverage() == []
    assert s.latest_fetch("congress-trades") is None


def test_the_latest_fetch_is_the_most_recent_one():
    s = Store(":memory:")
    for stamp in ("2026-12-10T00:00:00+00:00", "2026-12-12T00:00:00+00:00"):
        s.record_coverage({"dataset": "congress-trades", "endpoint": "https://x/latest.json",
                           "fetched_at": stamp, "response_hash": "h" * 64, "rows": 1,
                           "source_id": "S119", "year": None}, rows=[], stored=0)
    assert s.latest_fetch("congress-trades")["fetched_at"].startswith("2026-12-12")


def test_a_store_on_disk_is_created_with_its_parent_directory(tmp_path):
    db = tmp_path / "nested" / "a007.db"
    s = Store(str(db))
    congress, _ = _rows()
    s.add_congress(congress)
    assert db.exists()
    assert len(Store(str(db)).congress()) == len(congress)
