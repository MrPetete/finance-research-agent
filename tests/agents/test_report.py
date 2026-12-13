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
