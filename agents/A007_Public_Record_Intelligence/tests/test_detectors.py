"""Detector honesty. Each test names the claim the detector must NOT make.

Both detectors are muted (`maturity: implemented`, AGENTS.md §10) -- these tests are about
what they may assert at all, not about their error rate, which is unmeasured.
"""
from agents.A007_Public_Record_Intelligence.intelligence.cluster import (
    detect_congress_clusters,
    detect_congress_insider_correlation,
)
from agents.A007_Public_Record_Intelligence.ingestion import dumps
from agents.A007_Public_Record_Intelligence.normalization.cleaner import (
    normalize_congress_row,
    normalize_insider_row,
)


def congress(**over):
    base = {"id": "c1", "politician": "Member One", "ticker": "NVDA", "side": "buy",
            "transaction_date": "2026-09-01", "filing_date": "2026-09-10", "needs_review": False}
    return {**base, **over}


def insider(**over):
    base = {"id": "i1", "insider_name": "Insider One", "ticker": "NVDA", "side": "buy",
            "sec_code": "P", "transaction_date": "2026-09-01", "filing_date": "2026-09-03",
            "needs_review": False, "is_derivative": False}
    return {**base, **over}


# --- clusters -------------------------------------------------------------------------

def test_two_members_buying_one_ticker_in_the_window_is_a_cluster():
    [c] = detect_congress_clusters([congress(), congress(id="c2", politician="Member Two",
                                                        transaction_date="2026-09-02",
                                                        filing_date="2026-09-11")])
    assert c["detector_id"] == "DET-PUBREC-CLUSTER-01"
    assert c["ticker"] == "NVDA" and c["side"] == "buy"
    assert sorted(c["politicians"]) == ["Member One", "Member Two"]


def test_one_member_filing_twice_is_not_a_cluster():
    """regression: min_trades counted rows, so one person's two lines of the same filing read
    as two politicians agreeing. A cluster is about breadth of filers, not row count."""
    assert detect_congress_clusters([congress(), congress(id="c2", transaction_date="2026-09-02")]) == []


def test_opposite_sides_do_not_cluster():
    assert detect_congress_clusters([congress(), congress(id="c2", politician="Member Two", side="sell")]) == []


def test_rows_with_no_disclosed_symbol_never_cluster_together():
    """93% of live congressional rows name no ticker. Grouping them under a null key would
    manufacture a cluster out of unrelated bonds and funds."""
    rows = [congress(id="c1", ticker=None), congress(id="c2", ticker=None, politician="Member Two")]
    assert detect_congress_clusters(rows) == []


def test_a_side_the_feed_did_not_state_never_clusters():
    rows = [congress(id="c1", side=None), congress(id="c2", side=None, politician="Member Two")]
    assert detect_congress_clusters(rows) == []


def test_a_row_the_publisher_flagged_for_review_is_not_used_as_evidence():
    """`provenance.needsReview` is the publisher saying its own parser is unsure. Building a
    finding on it would cite a source that does not vouch for itself."""
    rows = [congress(), congress(id="c2", politician="Member Two", needs_review=True)]
    assert detect_congress_clusters(rows) == []


def test_a_cluster_reports_when_its_last_evidence_became_public():
    [c] = detect_congress_clusters([congress(), congress(id="c2", politician="Member Two",
                                                        filing_date="2026-09-11")])
    assert c["known_at"] == "2026-09-11"


def test_known_at_is_unknown_when_a_filing_date_is_missing():
    rows = [congress(filing_date=None), congress(id="c2", politician="Member Two")]
    [c] = detect_congress_clusters(rows)
    assert c["known_at"] is None                   # "cannot be determined", not a guess


def test_trades_outside_the_window_do_not_cluster():
    rows = [congress(), congress(id="c2", politician="Member Two", transaction_date="2026-09-20",
                                 filing_date="2026-09-25")]
    assert detect_congress_clusters(rows, window_days=7) == []


# --- correlation ----------------------------------------------------------------------

def test_a_congress_buy_and_an_insider_open_market_purchase_correlate():
    """regression: congress says side "buy", EDGAR says code "P". String-equality on the raw
    values meant this detector could never fire on live data."""
    [c] = detect_congress_insider_correlation([congress()], [insider()])
    assert c["detector_id"] == "DET-PUBREC-CORRELATION-01"
    assert c["side"] == "buy"
    assert c["congress_politicians"] == ["Member One"]
    assert [i["name"] for i in c["insiders"]] == ["Insider One"]


def test_a_share_grant_is_not_an_insider_buying_alongside_congress():
    """An award (code A) is compensation, not a decision to buy. Correlating it with a
    congressional purchase would invent agreement between two unrelated events."""
    assert detect_congress_insider_correlation([congress()], [insider(sec_code="A", side=None)]) == []


def test_an_option_exercise_is_not_an_insider_buying():
    assert detect_congress_insider_correlation([congress()], [insider(sec_code="M", side=None)]) == []


def test_opposite_directions_do_not_correlate():
    assert detect_congress_insider_correlation([congress()], [insider(side="sell", sec_code="S")]) == []


def test_correlation_needs_a_disclosed_symbol_on_both_sides():
    assert detect_congress_insider_correlation([congress(ticker=None)], [insider()]) == []
    assert detect_congress_insider_correlation([congress()], [insider(ticker=None)]) == []


def test_one_insider_trade_with_two_congress_trades_is_one_finding():
    rows = [congress(), congress(id="c2", politician="Member Two", transaction_date="2026-09-02")]
    [c] = detect_congress_insider_correlation(rows, [insider()])
    assert sorted(c["congress_politicians"]) == ["Member One", "Member Two"]
    assert len(c["evidence_ids"]) == 3


def test_a_crowd_of_insiders_around_one_congress_trade_is_one_finding_not_many():
    """Measured on real data 2026-12-12: one congressional PG sale beside ten routine P&G
    executive sales produced ten findings, each naming one executive. Read quickly that looks
    like ten independent corroborations of one trade. It is one convergence with ten insiders
    in it, and the count is the fact -- a big issuer always has executives selling."""
    insiders = [insider(id=f"i{n}", insider_name=f"Insider {n}", side="sell", sec_code="S",
                        transaction_date="2026-09-02") for n in range(10)]
    [c] = detect_congress_insider_correlation([congress(side="sell")], insiders)
    assert c["insider_count"] == 10
    assert len(c["insiders"]) == 10
    assert c["congress_politicians"] == ["Member One"]
    assert len(c["evidence_ids"]) == 11


def test_two_separate_months_are_two_findings_not_one():
    """Grouping by ticker and side alone would fuse a January convergence with a September one."""
    rows = [congress(), congress(id="c2", politician="Member Two", transaction_date="2026-01-10",
                                 filing_date="2026-01-20")]
    insiders = [insider(), insider(id="i2", insider_name="Insider Two", transaction_date="2026-01-11",
                                   filing_date="2026-01-15")]
    assert len(detect_congress_insider_correlation(rows, insiders)) == 2


def test_each_insider_in_a_finding_keeps_its_own_code_and_name():
    insiders = [insider(), insider(id="i2", insider_name="Insider Two", transaction_date="2026-09-03")]
    [c] = detect_congress_insider_correlation([congress()], insiders)
    assert {i["name"] for i in c["insiders"]} == {"Insider One", "Insider Two"}
    assert {i["sec_code"] for i in c["insiders"]} == {"P"}


def test_correlation_known_at_is_the_latest_filing_of_all_its_evidence():
    [c] = detect_congress_insider_correlation([congress()], [insider()])
    assert c["known_at"] == "2026-09-10"           # congress filed 09-10, insider 09-03


def test_a_derivative_line_is_marked_on_the_finding():
    """Buying a derivative is not buying the stock. The detector may report it, but a consumer
    must be able to see which it was."""
    [c] = detect_congress_insider_correlation([congress()], [insider(is_derivative=True)])
    assert c["insiders"][0]["is_derivative"] is True


# --- against the production-shaped fixtures -------------------------------------------

def test_the_offline_fixtures_produce_exactly_one_cluster_and_one_correlation():
    c = [normalize_congress_row(r) for r in dumps.mock_congress_rows()]
    i = [normalize_insider_row(r) for r in dumps.mock_insider_rows()]
    clusters = detect_congress_clusters(c)
    corrs = detect_congress_insider_correlation(c, i)
    assert len(clusters) == 1 and clusters[0]["ticker"] == "NVDA"
    # only the P row is a buy; the grant (A) and the exercise (M) are side-less
    assert len(corrs) == 1 and [i["name"] for i in corrs[0]["insiders"]] == ["Insider One"]


def test_detectors_report_nothing_on_an_empty_store():
    assert detect_congress_clusters([]) == []
    assert detect_congress_insider_correlation([], []) == []
