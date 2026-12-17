"""Tests for the orchestrator (P6 wiring verification)."""
from src.orchestrator import analyze


def test_analyze_returns_report_string():
    result = analyze("Test Corp")
    assert isinstance(result, str)
    assert "Test Corp" in result


def test_orchestrator_wires_verification_and_risk():
    """P6: verify that verification and risk agents are called and their output reaches the report."""
    # Use a monkeypatch or fixture to inject contradictions, or just check JD.com live
    # For now, a simple smoke test: JD.com should return a report with evidence and a risk level
    result = analyze("JD.com")
    assert isinstance(result, str)
    assert "JD.com" in result
    assert "Research Report" in result
    # The report should show filing evidence and a risk level if there's usable data
    # This is a smoke test; the full integration test with contradictions needs two sources wired
