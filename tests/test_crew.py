import pytest

from src.agents import research_agent
from src.agents.research_agent import run_research
from src.crew import run_crew_state

MOCK = {
    "company": "JD.com, Inc.",
    "sources": [{"source_id": "S01"}],
    "raw_data": [{"metric": "Revenue", "value": 1158819000000, "currency": "CNY"}],
}


@pytest.mark.parametrize("name", ["JD", "JD.com", "JD.com, Inc.", "  jd.COM  ", "jd.com, inc."])
def test_supported_names_call_collector(monkeypatch, name):
    calls = []

    def fake(**kw):
        calls.append(kw)
        return MOCK

    monkeypatch.setattr(research_agent, "build_result", fake)
    result = run_research(name)
    assert len(calls) == 1
    assert calls[0]["cik_int"] == 1549802
    assert calls[0]["fiscal_year_end"] == "2024-12-31"
    assert result["raw_data"] == MOCK["raw_data"]


@pytest.mark.parametrize("name", ["Jdsports plc", "JD Sports Fashion plc", "", "Alibaba"])
def test_other_names_skip_collector(monkeypatch, name):
    def boom(**kw):
        raise AssertionError("collector must not be called")

    monkeypatch.setattr(research_agent, "build_result", boom)
    assert run_research(name)["raw_data"] == []


@pytest.mark.integration
def test_crew_runs_end_to_end():
    state = run_crew_state("JD.com, Inc.")
    assert state["report"].startswith("# JD.com, Inc.")
    assert state["sources"], "no sources collected"
    assert state["raw_data"], "no evidence collected"
    point = state["raw_data"][0]
    assert point["metric"] == "Revenue"
    assert point["value"] and point["value"] > 0
    assert point.get("error") is None
