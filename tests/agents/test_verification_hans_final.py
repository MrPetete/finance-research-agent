"""Tests for Hans's three final Week 2 issues (Dec 16)."""
from src.agents.verification_agent import run_verification
from src.agents.report_agent import generate_report


def test_contradiction_rule_message_shows_correct_threshold():
    """Issue 1: ownership contradictions should say '0.5pp', not '10%'."""
    data = {
        "company": "JD.com",
        "sources": [{"source_id": "S01"}, {"source_id": "S02"}],
        "raw_data": [
            {"source_id": "S01", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09-16"},
            {"source_id": "S02", "metric": "jd_ownership_pct_of_dada", "value": 70.0, "unit": "percent", "event_date": "2024-09-16"},
        ],
    }
    result = run_verification(data)
    assert len(result["contradictions"]) == 1
    rule = result["contradictions"][0]["rule"]
    assert "0.5" in rule or "percentage point" in rule.lower()
    assert "10%" not in rule


def test_two_records_from_same_filing_do_not_count_as_agreement():
    """Issue 2: same source_id on both records → no agreement, no contradiction."""
    data = {
        "company": "JD.com",
        "sources": [{"source_id": "S01", "url": "https://sec.gov/1"}],
        "raw_data": [
            {"source_id": "S01", "metric": "m", "value": 100, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
            {"source_id": "S01", "metric": "m", "value": 100, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
        ],
    }
    result = run_verification(data)
    assert result["contradictions"] == []
    assert result["verified_facts"] == []


def test_report_shows_verified_facts_section():
    """Issue 3: report displays agreements with both values and citations."""
    data = {
        "company": "JD.com",
        "sources": [
            {"source_id": "S01", "publisher": "JD.com, Inc.", "document_type": "20-F", "filing_date": "2025-04-17", "url": "https://sec.gov/jd"},
            {"source_id": "S02", "publisher": "Dada Nexus Limited", "document_type": "6-K", "filing_date": "2024-09-16", "url": "https://sec.gov/dada"},
        ],
        "raw_data": [
            {"source_id": "S01", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09-16"},
            {"source_id": "S02", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09-16"},
        ],
        "verified_facts": [
            {
                "metric": "jd_ownership_pct_of_dada",
                "period": "2024-09-16",
                "period_type": "event",
                "unit": "percent",
                "values": [63.2, 63.2],
                "source_ids": ["S01", "S02"],
                "source_count": 2,
                "agreement": True,
            }
        ],
        "contradictions": [],
        "risk_level": "low",
    }
    report = generate_report(data)
    assert "## Verified facts" in report or "## Agreements" in report
    assert "63.2" in report
    assert "S01" in report and "S02" in report
    assert "exact match" in report.lower() or "agreement" in report.lower()
