from src.agents.risk_agent import run_risk_analysis


def test_run_risk_analysis_returns_expected_shape():
    sample = {"verified_facts": [], "contradictions": []}
    result = run_risk_analysis(sample)
    assert result["risk_level"] in ("low", "medium", "high")
    assert "flags" in result
    assert isinstance(result["flags"], list)
