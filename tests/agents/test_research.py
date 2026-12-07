from src.agents.research_agent import run_research


def test_run_research_returns_expected_shape():
    result = run_research("Test Corp")
    assert result["company"] == "Test Corp"
    assert "sources" in result
    assert "raw_data" in result
