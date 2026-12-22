"""Tests for the report agent (P5)."""
import pytest

from src.agents.report_agent import generate_report


def test_generate_report_returns_non_empty_string():
    sample = {"company": "Test Corp", "risk_level": "low", "flags": [],
              "verified_facts": [], "contradictions": []}
    result = generate_report(sample)
    assert isinstance(result, str)
    assert len(result) > 0
    assert "Test Corp" in result
    assert "No evidence found" in result
    assert "risk level" not in result.lower()


@pytest.mark.parametrize("invalid", [
    {"value": None}, {"unit": ""}, {"fiscal_year_end": ""},
    {"source_id": "missing"}, {"error": "extraction failed"},
])
def test_unusable_evidence_omits_risk(invalid):
    point = {
        "source_id": "S01", "value": 100, "unit": "CNY",
        "fiscal_year_end": "2024-12-31", "error": None,
    }
    result = generate_report({
        "company": "JD", "risk_level": "low",
        "sources": [{"source_id": "S01", "url": "https://www.sec.gov/test"}],
        "raw_data": [{**point, **invalid}],
    })
    assert "No evidence found" in result
    assert "risk level" not in result.lower()


def test_report_shows_contradictions():
    """P5: contradictions appear in the report with both values and their sources."""
    data = {
        "company": "JD.com",
        "risk_level": "medium",
        "sources": [
            {"source_id": "S1", "publisher": "SEC", "document_type": "20-F", "url": "https://sec.gov/1"},
            {"source_id": "S2", "publisher": "News", "document_type": "article", "url": "https://news.com/1"},
        ],
        "raw_data": [
            {"source_id": "S1", "metric": "Revenue", "value": 1000, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
            {"source_id": "S2", "metric": "Revenue", "value": 1200, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
        ],
        "contradictions": [
            {
                "metric": "Revenue",
                "period": "2024-12-31",
                "unit": "CNY",
                "values": [1000, 1200],
                "source_ids": ["S1", "S2"],
                "rule": "values differ by more than 10%",
            }
        ],
        "verified_facts": [],
    }
    result = generate_report(data)
    assert "## Contradictions" in result
    assert "Revenue" in result
    assert "1,000" in result
    assert "1,200" in result
    assert "S1" in result
    assert "S2" in result
    assert "10%" in result or "differ" in result


def test_report_with_no_contradictions():
    """No contradictions → no contradictions section."""
    data = {
        "company": "JD.com",
        "risk_level": "low",
        "sources": [{"source_id": "S1", "url": "https://sec.gov/1"}],
        "raw_data": [
            {"source_id": "S1", "metric": "Revenue", "value": 1000, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
        ],
        "contradictions": [],
        "verified_facts": [{"metric": "Revenue", "value": 1000}],
    }
    result = generate_report(data)
    assert "## Contradictions" not in result
    # H1: risk suppressed when no contradictions and verified_facts has no agreement flag
    # (verified_facts without agreement means no real verification happened)
    assert "low" not in result or "agreement" in result


def test_synthetic_contradiction_is_labelled():
    data = {"company": "X", "contradictions": [{"metric": "m", "period": "2024-09-16", "unit": "percent",
            "values": [63.2, 80.0], "source_ids": ["S01", "S02"], "rule": "r", "synthetic": True}]}
    assert "Synthetic test data" in generate_report(data)
