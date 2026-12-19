"""Tests for the orchestrator (P6 wiring verification)."""
from src import orchestrator
from src.orchestrator import analyze


def test_analyze_returns_report_string():
    result = analyze("Test Corp")
    assert isinstance(result, str)
    assert "Test Corp" in result


def test_orchestrator_wires_verification_and_risk(monkeypatch, conflicting_research):
    monkeypatch.setattr(
        orchestrator, "run_research_with_meta", lambda company: (conflicting_research, None)
    )
    report = analyze("Example Company")
    assert "## Contradictions" in report
    assert "CNY 100, 125 from sources S01, S02" in report
    assert "**Prototype risk level:** high" in report
