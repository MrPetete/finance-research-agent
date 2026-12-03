from src.agents.report_agent import generate_report


def test_generate_report_returns_non_empty_string():
    sample = {"company": "Test Corp", "risk_level": "low", "flags": [],
              "verified_facts": [], "contradictions": []}
    result = generate_report(sample)
    assert isinstance(result, str)
    assert len(result) > 0
    assert "Test Corp" in result
