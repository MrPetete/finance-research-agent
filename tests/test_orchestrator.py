from src.orchestrator import analyze


def test_analyze_returns_report_string():
    result = analyze("Test Corp")
    assert isinstance(result, str)
    assert "Test Corp" in result
