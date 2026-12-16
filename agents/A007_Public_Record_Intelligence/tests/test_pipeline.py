"""End-to-end: fetch -> normalize -> store -> coverage -> detectors, and the CLI that runs it.

Replaces the mock-shape suite (`test_hardening.py`, and this file's earlier contents). The
three defect classes those tests guarded are each re-covered by name:
  * natural-key ids / rerun dedup -> test_store.test_rerunning_the_same_fetch_does_not_duplicate_rows
                                     test_live_feed.test_the_feeds_own_row_id_is_what_makes_a_row_unique
  * known_at                      -> test_detectors.test_a_cluster_reports_when_its_last_evidence_became_public
                                     test_detectors.test_known_at_is_unknown_when_a_filing_date_is_missing
  * a failed fetch is not "empty" -> test_ingestion.test_a_network_error_is_raised_not_swallowed_into_zero_rows
                                     test_ingestion.test_a_body_that_is_not_an_array_is_an_error_not_an_empty_day
"""
import json
import urllib.error

from agents.A007_Public_Record_Intelligence import cli
from agents.A007_Public_Record_Intelligence.ingestion import dumps
from agents.A007_Public_Record_Intelligence.store.db import Store

CONGRESS_BODY = json.dumps(dumps.mock_congress_rows()).encode()
INSIDER_BODY = json.dumps(dumps.mock_insider_rows()).encode()


def fake_feed(congress=CONGRESS_BODY, insider=INSIDER_BODY):
    """An offline stand-in for the dump mirror, routed by URL like the real one."""
    def fetch(url):
        if "congress" in url:
            if isinstance(congress, Exception):
                raise congress
            return congress
        if isinstance(insider, Exception):
            raise insider
        return insider
    return fetch


def test_a_poll_stores_both_datasets_and_records_what_it_observed(tmp_path):
    db = str(tmp_path / "a007.db")
    rc = cli.poll(db_path=db, fetcher=fake_feed())
    assert rc == 0
    s = Store(db)
    assert s.counts() == {"congress_trades": 4, "insider_trades": 4, "fetches": 2}
    assert {c["dataset"] for c in s.coverage()} == {"congress-trades", "insider-transactions"}


def test_a_second_poll_adds_no_trades_and_leaves_the_window_observed(tmp_path):
    """Polling twice must not duplicate a single trade, and must still leave a current
    observation of the window. Two fetches of one publish inside the same second are one
    observation -- the key is (dataset, year, fetched_at) and the body hash is identical -- so
    this asserts the observation, not a row count."""
    db = str(tmp_path / "a007.db")
    cli.poll(db_path=db, fetcher=fake_feed())
    cli.poll(db_path=db, fetcher=fake_feed())
    s = Store(db)
    assert s.counts()["congress_trades"] == 4
    latest = s.latest_fetch("congress-trades")
    assert latest["rows_fetched"] == 4
    assert latest["rows_stored"] == 0                  # the second poll found nothing new


def test_the_pipeline_finds_the_one_cluster_and_the_one_correlation(tmp_path):
    db = str(tmp_path / "a007.db")
    cli.poll(db_path=db, fetcher=fake_feed())
    findings = cli.findings(db_path=db, as_data=True)
    clusters = [f for f in findings if f["detector_id"] == "DET-PUBREC-CLUSTER-01"]
    corrs = [f for f in findings if f["detector_id"] == "DET-PUBREC-CORRELATION-01"]
    assert len(clusters) == 1 and clusters[0]["ticker"] == "NVDA"
    assert len(corrs) == 1


def test_every_finding_is_muted_and_withholds_confidence(tmp_path):
    """Both detectors are `maturity: implemented`. Nothing they produce may alert, and none of
    it may carry a confidence number, until a backtest measures them (AGENTS.md §10)."""
    db = str(tmp_path / "a007.db")
    cli.poll(db_path=db, fetcher=fake_feed())
    findings = cli.findings(db_path=db, as_data=True)
    assert findings
    assert all(f["alert_allowed"] is False for f in findings)
    assert all(f["confidence"] == "withheld" for f in findings)


def test_every_finding_cites_a_primary_source_url(tmp_path):
    db = str(tmp_path / "a007.db")
    cli.poll(db_path=db, fetcher=fake_feed())
    for f in cli.findings(db_path=db, as_data=True):
        assert f["evidence_urls"] and all(u.startswith("https://") for u in f["evidence_urls"])


# --- failure is isolated, and never stored as an observation -------------------------

def test_one_dataset_failing_does_not_stop_the_other(tmp_path):
    db = str(tmp_path / "a007.db")
    rc = cli.poll(db_path=db, fetcher=fake_feed(congress=urllib.error.URLError("down")))
    assert rc == 1                                        # the failure is reported, not hidden
    s = Store(db)
    assert s.counts()["insider_trades"] == 4              # the healthy half still landed
    assert s.counts()["congress_trades"] == 0


def test_a_failed_fetch_leaves_no_coverage_row(tmp_path):
    """regression: a failed fetch that still recorded coverage would license the claim "we
    observed this window and found nothing" -- the exact false absence the law forbids."""
    db = str(tmp_path / "a007.db")
    cli.poll(db_path=db, fetcher=fake_feed(congress=urllib.error.URLError("down")))
    assert [c["dataset"] for c in Store(db).coverage()] == ["insider-transactions"]


def test_a_malformed_body_is_a_failure_not_a_quiet_day(tmp_path):
    db = str(tmp_path / "a007.db")
    rc = cli.poll(db_path=db, fetcher=fake_feed(congress=b'{"message":"rate limited"}'))
    assert rc == 1
    assert Store(db).counts()["congress_trades"] == 0


# --- the CLI's own contract -----------------------------------------------------------

def test_doctor_passes_on_a_correctly_declared_agent():
    assert cli.doctor() == 0


def test_findings_on_an_unobserved_store_reports_no_coverage_rather_than_no_clusters(tmp_path, capsys):
    db = str(tmp_path / "empty.db")
    rc = cli.findings(db_path=db)
    out = capsys.readouterr().out
    assert rc == 0
    assert "cannot be determined" in out.lower()
    assert "0 cluster" not in out.lower()                 # absence is not a finding


def test_demo_runs_the_whole_pipeline_offline():
    assert cli.demo() == 0


def test_backfill_reads_a_year_shard(tmp_path):
    import gzip
    db = str(tmp_path / "a007.db")
    body = gzip.compress(CONGRESS_BODY)
    rc = cli.poll(db_path=db, year=2026, datasets=["congress-trades"], fetcher=lambda u: body)
    assert rc == 0
    cov = Store(db).coverage()[0]
    assert cov["year"] == 2026 and cov["endpoint"].endswith("snapshot-2026.json.gz")
