"""Tests for metric-specific tolerance (Hans Dec 16)."""
from src.agents.verification_agent import run_verification


def test_ownership_tolerance_half_percentage_point():
    """Ownership: 0.5pp tolerance. 63.2% vs 63.4% is 0.2pp → within tolerance."""
    data = {
        "company": "JD.com",
        "sources": [{"source_id": "S01"}, {"source_id": "S02"}],
        "raw_data": [
            {"source_id": "S01", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09-16"},
            {"source_id": "S02", "metric": "jd_ownership_pct_of_dada", "value": 63.4, "unit": "percent", "event_date": "2024-09-16"},
        ],
    }
    result = run_verification(data)
    assert result["contradictions"] == []
    assert len(result["verified_facts"]) == 1
    vf = result["verified_facts"][0]
    assert vf["values"] == [63.2, 63.4]
    assert vf["agreement"] is True


def test_ownership_exceeds_half_percentage_point_is_contradiction():
    """63.2% vs 64.0% is 0.8pp → exceeds 0.5pp tolerance → contradiction."""
    data = {
        "company": "JD.com",
        "sources": [{"source_id": "S01"}, {"source_id": "S02"}],
        "raw_data": [
            {"source_id": "S01", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09-16"},
            {"source_id": "S02", "metric": "jd_ownership_pct_of_dada", "value": 64.0, "unit": "percent", "event_date": "2024-09-16"},
        ],
    }
    result = run_verification(data)
    assert len(result["contradictions"]) == 1
    assert result["verified_facts"] == []


def test_revenue_keeps_10_percent_relative_tolerance():
    """Revenue: 10% relative difference. 1000 vs 1090 is 9% → within tolerance."""
    data = {
        "company": "JD.com",
        "sources": [{"source_id": "S01"}, {"source_id": "S02"}],
        "raw_data": [
            {"source_id": "S01", "metric": "Revenue", "value": 1000, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
            {"source_id": "S02", "metric": "Revenue", "value": 1090, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
        ],
    }
    result = run_verification(data)
    assert result["contradictions"] == []
    assert len(result["verified_facts"]) == 1


def test_revenue_exceeds_10_percent_is_contradiction():
    """1000 vs 1200 is 20% → exceeds 10% → contradiction."""
    data = {
        "company": "JD.com",
        "sources": [{"source_id": "S01"}, {"source_id": "S02"}],
        "raw_data": [
            {"source_id": "S01", "metric": "Revenue", "value": 1000, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
            {"source_id": "S02", "metric": "Revenue", "value": 1200, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
        ],
    }
    result = run_verification(data)
    assert len(result["contradictions"]) == 1
