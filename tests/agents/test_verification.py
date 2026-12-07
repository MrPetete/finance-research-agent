from src.agents.verification_agent import run_verification


def test_run_verification_returns_expected_shape():
    sample = {"company": "Test Corp", "sources": [], "raw_data": []}
    result = run_verification(sample)
    assert "verified_facts" in result
    assert "contradictions" in result
    assert isinstance(result["contradictions"], list)
