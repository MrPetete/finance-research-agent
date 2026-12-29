import pytest

from src.agents import research_agent
from src.agents.research_agent import run_research

META = {"origin": "cache", "retrieved_at_utc": "2026-12-11T14:06:37+00:00"}
MOCK = {
    "company": "JD.com, Inc.",
    "sources": [{"source_id": "S01", "publisher": "SEC EDGAR", "document_type": "20-F",
                 "filing_date": "2026-04-16", "url": "https://www.sec.gov/test",
                 "content_class": "synthetic"}],
    "raw_data": [{"source_id": "S01", "metric": "Revenue", "value": 1158819000000,
                  "unit": "CNY", "fiscal_year_end": "2024-12-31", "error": None}],
}


@pytest.fixture
def ownership_unavailable(monkeypatch):
    """Keep the original revenue-only assertions independent of network and cache."""
    from src.tools.ownership_cache import CacheMiss

    def unavailable(**kwargs):
        raise CacheMiss("synthetic ownership miss")

    monkeypatch.setattr(research_agent, "build_ownership_result_cached", unavailable)


@pytest.mark.parametrize("name", ["JD", "JD.com", "JD.com, Inc.", "  jd.COM  ", "jd.com, inc."])
def test_supported_names_call_collector(monkeypatch, ownership_unavailable, name):
    calls = []

    def fake(**kw):
        calls.append(kw)
        return MOCK, META

    monkeypatch.setattr(research_agent, "build_result_cached", fake)
    result = run_research(name)
    assert len(calls) == 1
    assert calls[0]["cik_int"] == 1549802
    assert calls[0]["fiscal_year_end"] == "2024-12-31"
    assert result["raw_data"] == MOCK["raw_data"]


@pytest.mark.parametrize("name", ["Jdsports plc", "JD Sports Fashion plc", "", "Alibaba"])
def test_other_names_skip_collector(monkeypatch, name):
    def boom(**kw):
        raise AssertionError("collector must not be called")

    monkeypatch.setattr(research_agent, "build_result_cached", boom)
    monkeypatch.setattr(research_agent, "build_ownership_result_cached", boom)
    assert run_research(name)["raw_data"] == []


@pytest.mark.integration
def test_crew_runs_end_to_end():
    from src.crew import run_crew_state

    from time import perf_counter

    start = perf_counter()
    state = run_crew_state("JD.com, Inc.")
    elapsed = perf_counter() - start
    meta = state["evidence"]
    print(f"CrewAI JD: {elapsed:.3f}s, mode={meta['mode']}, origin={meta['origin']}")
    assert meta["coverage"] == {"revenue_available": True, "ownership_usable": 2}
    if meta["mode"] == "refresh":
        assert meta["origin"] == "live"
    revenue = next(r for r in state["raw_data"] if r["metric"] == "Revenue")
    assert not revenue.get("error") and revenue["value"] == 1158819000000
    fact, = state["verified_facts"]
    assert fact["metric"] == "jd_ownership_pct_of_dada"
    assert fact["values"] == [63.2, 63.2]
    assert set(fact["source_ids"]) == {"html:0001193125-25-083473", "html:0001104659-24-100255"}
    assert not state["contradictions"] and state["risk_level"] == "low"
    report = state["report"]
    assert report.startswith("# JD.com, Inc.")
    assert "1,158,819,000,000" in report and "63.2" in report
    assert len(state["sources"]) == 3
    for source in state["sources"]:
        assert source["content_class"] == "real" and source["url"] in report


def test_all_aliases_share_one_cache_key(monkeypatch, ownership_unavailable):
    names = []
    monkeypatch.setattr(research_agent, "build_result_cached",
                        lambda **kw: (names.append(kw["company_name"]) or MOCK, META))
    for n in ["JD", "jd.com", "JD.com, Inc."]:
        run_research(n)
    assert set(names) == {"JD.com, Inc."}


def test_meta_and_report_show_cached_origin(monkeypatch, ownership_unavailable):
    from src.agents.report_agent import generate_report
    monkeypatch.setattr(research_agent, "build_result_cached", lambda **kw: (MOCK, META))
    result, meta = research_agent.run_research_with_meta("JD")
    assert "evidence" not in result and meta["origin"] == "cache"
    report = generate_report({**result, "evidence": meta})
    assert "**Evidence:** cached" in report and "2026-12-11T14:06:37+00:00" in report
    assert "1,158,819,000,000" in report and "2024-12-31" in report
    assert "https://www.sec.gov/test" in report
    live = generate_report({**MOCK, "evidence": {"origin": "live", "retrieved_at_utc": "t"}})
    assert "**Evidence:** live" in live
    assert "Evidence" not in generate_report({"company": "X"})


def test_unsupported_company_has_no_evidence_meta():
    assert research_agent.run_research_with_meta("Alibaba")[1] is None


def test_edgar_cache_mode_env(monkeypatch, ownership_unavailable):
    seen = []
    monkeypatch.setattr(research_agent, "build_result_cached", lambda **kw: (seen.append(kw["mode"]) or MOCK, META))
    monkeypatch.setenv("EDGAR_CACHE_MODE", "offline")
    run_research("JD")
    monkeypatch.delenv("EDGAR_CACHE_MODE")
    run_research("JD")
    assert seen == ["offline", "auto"]

@pytest.mark.parametrize("name", ["JD.com, Inc", "Alibaba", ""])
def test_no_evidence_report_has_no_risk_rating(name):
    from src.agents.report_agent import generate_report
    result, meta = research_agent.run_research_with_meta(name)
    report = generate_report({**result, "evidence": meta, "risk_level": "low"})
    assert "No evidence found" in report
    assert "Risk Level" not in report and "Evidence:" not in report


def test_failed_extraction_counts_as_no_evidence():
    from src.agents.report_agent import generate_report
    data = {"company": "JD.com, Inc.", "risk_level": "low",
            "raw_data": [{"value": None, "error": "tag not found"}]}
    assert "No evidence found" in generate_report(data)
    data.update({
        "sources": [{"source_id": "S01", "url": "https://www.sec.gov/test"}],
        "raw_data": [{"source_id": "S01", "value": 1, "unit": "CNY",
                      "fiscal_year_end": "2024-12-31", "error": None}],
    })
    assert "Evidence disagreement risk" not in generate_report(data)  # H1: no risk without verification
