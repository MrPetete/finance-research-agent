"""Tests for the verification agent (Hans's two follow-ups, Dec 16)."""
import pytest
from src.agents.verification_agent import run_verification


def test_verified_facts_keep_both_original_values_not_average():
    """Hans issue 1: averaging creates a figure neither source reported."""
    data = {
        "company": "JD.com",
        "sources": [{"source_id": "S01"}, {"source_id": "S02"}],
        "raw_data": [
            {"source_id": "S01", "metric": "ownership", "value": 63.2, "unit": "percent", "event_date": "2024-09-16"},
            {"source_id": "S02", "metric": "ownership", "value": 63.4, "unit": "percent", "event_date": "2024-09-16"},
        ],
    }
    result = run_verification(data)
    assert result["contradictions"] == []
    assert len(result["verified_facts"]) == 1
    vf = result["verified_facts"][0]
    assert vf["values"] == [63.2, 63.4]
    assert vf["source_ids"] == ["S01", "S02"]
    assert "within tolerance" in vf.get("note", "").lower() or vf.get("agreement") is True


def test_records_with_extraction_errors_are_excluded_from_comparison():
    """Hans issue 2: failed extractions still enter comparison."""
    data = {
        "company": "JD.com",
        "sources": [{"source_id": "S01"}, {"source_id": "S02"}],
        "raw_data": [
            {"source_id": "S01", "metric": "ownership", "value": 63.2, "unit": "percent", "event_date": "2024-09-16", "error": None},
            {"source_id": "S02", "metric": "ownership", "value": 80.0, "unit": "percent", "event_date": "2024-09-16", "error": "ambiguous_event"},
        ],
    }
    result = run_verification(data)
    # only one usable source → no contradiction, no verified fact
    assert result["contradictions"] == []
    assert result["verified_facts"] == []


def test_fewer_than_two_usable_sources_no_agreement_no_contradiction():
    """One usable source after error exclusion → neither agreement nor contradiction."""
    data = {
        "company": "JD.com",
        "sources": [{"source_id": "S01"}],
        "raw_data": [
            {"source_id": "S01", "metric": "m", "value": 100, "unit": "CNY", "fiscal_year_end": "2024-12-31", "error": None},
        ],
    }
    result = run_verification(data)
    assert result["contradictions"] == []
    assert result["verified_facts"] == []
