"""Tests for transaction_id grouping (Hans Dec 16 date-precision issue)."""
from src.agents.verification_agent import run_verification
from src.agents.report_agent import generate_report


def test_transaction_id_groups_different_date_precision():
    """JD "2024-09" and Dada "2024-09-16" with same transaction_id → agreement."""
    data = {
        "company": "JD.com",
        "sources": [
            {"source_id": "S01", "origin_id": "edgar:20f:0001193125-25-083473", "publisher": "JD.com, Inc.", "document_type": "20-F", "url": "https://sec.gov/jd"},
            {"source_id": "S02", "origin_id": "edgar:6k:0001104659-24-100255", "publisher": "Dada Nexus Limited", "document_type": "6-K", "url": "https://sec.gov/dada"},
        ],
        "raw_data": [
            {"source_id": "S01", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09", "transaction_id": "walmart_dada_2024_09"},
            {"source_id": "S02", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09-16", "transaction_id": "walmart_dada_2024_09"},
        ],
    }
    result = run_verification(data)
    assert result["contradictions"] == []
    assert len(result["verified_facts"]) == 1
    vf = result["verified_facts"][0]
    assert vf["values"] == [63.2, 63.2]
    assert vf["source_ids"] == ["S01", "S02"]
    assert vf.get("transaction_id") == "walmart_dada_2024_09"


def test_transaction_id_absent_uses_period_grouping():
    """Revenue without transaction_id still groups by fiscal_year_end."""
    data = {
        "company": "JD.com",
        "sources": [{"source_id": "S01", "url": "https://sec.gov/1"}, {"source_id": "S02", "url": "https://sec.gov/2"}],
        "raw_data": [
            {"source_id": "S01", "metric": "Revenue", "value": 1000, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
            {"source_id": "S02", "metric": "Revenue", "value": 1000, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
        ],
    }
    result = run_verification(data)
    assert len(result["verified_facts"]) == 1


def test_report_shows_dates_attributed_to_sources():
    """Report shows each date with its source (Hans: avoid looking like conflicting dates)."""
    data = {
        "company": "JD.com",
        "sources": [
            {"source_id": "S01", "origin_id": "edgar:20f:xxx", "publisher": "JD.com, Inc.", "document_type": "20-F", "filing_date": "2025-04-17", "url": "https://sec.gov/jd"},
            {"source_id": "S02", "origin_id": "edgar:6k:yyy", "publisher": "Dada Nexus Limited", "document_type": "6-K", "filing_date": "2024-09-16", "url": "https://sec.gov/dada"},
        ],
        "raw_data": [
            {"source_id": "S01", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09", "transaction_id": "walmart_dada_2024_09"},
            {"source_id": "S02", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09-16", "transaction_id": "walmart_dada_2024_09"},
        ],
        "verified_facts": [
            {
                "metric": "jd_ownership_pct_of_dada",
                "transaction_id": "walmart_dada_2024_09",
                "unit": "percent",
                "values": [63.2, 63.2],
                "source_ids": ["S01", "S02"],
                "event_dates": ["2024-09", "2024-09-16"],
                "agreement": True,
            }
        ],
        "contradictions": [],
        "risk_level": "low",
    }
    report = generate_report(data)
    # Hans: "JD 20-F — September 2024", "Dada 6-K — September 16, 2024 (announcement)"
    assert "20-F" in report and "2024-09" in report
    assert "6-K" in report and "2024-09-16" in report
    # dates should be near their source names, not bare
