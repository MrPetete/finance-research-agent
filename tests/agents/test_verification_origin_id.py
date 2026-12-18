"""Test for Hans's origin_id distinct-source check (Dec 16)."""
from src.agents.verification_agent import run_verification


def test_same_filing_origin_id_produces_no_contradiction_or_agreement():
    """Two conflicting records from the same filing origin → neither contradiction nor agreement."""
    data = {
        "company": "JD.com",
        "sources": [
            {"source_id": "S01", "origin_id": "edgar:20f:0001193125-25-083473", "url": "https://sec.gov/1"},
            {"source_id": "S02", "origin_id": "edgar:20f:0001193125-25-083473", "url": "https://sec.gov/1"},  # same filing, different extract
        ],
        "raw_data": [
            {"source_id": "S01", "metric": "m", "value": 100, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
            {"source_id": "S02", "metric": "m", "value": 200, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
        ],
    }
    result = run_verification(data)
    assert result["contradictions"] == []
    assert result["verified_facts"] == []


def test_distinct_origin_ids_produce_contradiction():
    """Different filings → real contradiction."""
    data = {
        "company": "JD.com",
        "sources": [
            {"source_id": "S01", "origin_id": "edgar:20f:0001193125-25-083473", "url": "https://sec.gov/1"},
            {"source_id": "S02", "origin_id": "edgar:6k:0001104659-24-100255", "url": "https://sec.gov/2"},
        ],
        "raw_data": [
            {"source_id": "S01", "metric": "m", "value": 100, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
            {"source_id": "S02", "metric": "m", "value": 200, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
        ],
    }
    result = run_verification(data)
    assert len(result["contradictions"]) == 1
