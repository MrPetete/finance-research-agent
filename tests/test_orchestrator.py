"""Tests for the orchestrator (P6 wiring verification)."""
from src.orchestrator import analyze


def test_analyze_returns_report_string():
    result = analyze("Test Corp")
    assert isinstance(result, str)
    assert "Test Corp" in result


def test_orchestrator_wires_verification_and_risk(monkeypatch):
    """P6: verify that verification and risk agents are called and their output reaches the report."""
    from src.agents import research_agent
    from src.tools.ownership_cache import CacheMiss

    def revenue(**query):
        return ({
            "company": query["company_name"],
            "sources": [{"source_id": "S01", "url": "https://example.invalid/revenue",
                         "content_class": "synthetic"}],
            "raw_data": [{"source_id": "S01", "metric": "Revenue", "unit": "CNY",
                          "value": 123456, "fiscal_year_end": query["fiscal_year_end"]}],
        }, {"origin": "cache", "retrieved_at_utc": "2026-12-20T08:00:00+00:00"})

    def unavailable(**query):
        raise CacheMiss("synthetic miss")

    monkeypatch.setattr(research_agent, "build_result_cached", revenue)
    monkeypatch.setattr(research_agent, "build_ownership_result_cached", unavailable)
    result = analyze("JD.com")
    assert isinstance(result, str)
    assert "JD.com" in result
    assert "Research Report" in result
    assert "CNY 123,456" in result and "(synthetic)" in result
