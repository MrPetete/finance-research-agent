"""Tests for Hans's three transaction_id report follow-ups (Dec 16)."""
from src.agents.report_agent import generate_report


def test_dada_6k_dates_labelled_announcement():
    """Hans: add '(announcement)' to Dada 6-K evidence dates."""
    data = {
        "company": "JD.com",
        "sources": [
            {"source_id": "S02", "publisher": "Dada Nexus Limited", "document_type": "6-K", "url": "https://sec.gov/dada"},
        ],
        "raw_data": [
            {"source_id": "S02", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09-16"},
        ],
        "verified_facts": [
            {
                "metric": "jd_ownership_pct_of_dada",
                "transaction_id": "walmart_dada_2024_09",
                "unit": "percent",
                "values": [63.2, 63.2],
                "source_ids": ["S01", "S02"],
                "event_dates": ["2024-09", "2024-09-16"],
            }
        ],
    }
    report = generate_report(data)
    assert "announcement" in report.lower()
    assert "2024-09-16" in report


def test_transaction_contradictions_show_dates_not_unknown():
    """Hans issue 1: transaction contradictions read period → (unknown). Show transaction context instead."""
    data = {
        "company": "JD.com",
        "sources": [
            {"source_id": "S01", "url": "https://sec.gov/jd"},
            {"source_id": "S02", "url": "https://sec.gov/dada"},
        ],
        "contradictions": [
            {
                "metric": "jd_ownership_pct_of_dada",
                "transaction_id": "walmart_dada_2024_09",
                "unit": "percent",
                "values": [63.2, 70.0],
                "source_ids": ["S01", "S02"],
                "event_dates": ["2024-09", "2024-09-16"],
                "rule": "values differ by more than 0.5 percentage points",
            }
        ],
    }
    report = generate_report(data)
    assert "(unknown)" not in report
    assert "2024-09" in report
    assert "2024-09-16" in report


def test_transaction_verified_facts_retain_filing_links():
    """Hans issue 2: transaction agreement rows dropped direct filing links. Retain them."""
    data = {
        "company": "JD.com",
        "sources": [
            {"source_id": "S01", "publisher": "JD.com, Inc.", "document_type": "20-F", "url": "https://sec.gov/jd"},
            {"source_id": "S02", "publisher": "Dada Nexus Limited", "document_type": "6-K", "url": "https://sec.gov/dada"},
        ],
        "verified_facts": [
            {
                "metric": "jd_ownership_pct_of_dada",
                "transaction_id": "walmart_dada_2024_09",
                "unit": "percent",
                "values": [63.2, 63.2],
                "source_ids": ["S01", "S02"],
                "event_dates": ["2024-09", "2024-09-16"],
            }
        ],
    }
    report = generate_report(data)
    assert "https://sec.gov/jd" in report
    assert "https://sec.gov/dada" in report
