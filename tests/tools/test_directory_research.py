"""The directory has no permission to expand the production research allowlist."""
from unittest.mock import patch

from src.agents import research_agent as ra
from src.tools import filing_revenue as fr
from src.tools.company_directory import CompanyDirectory
from src.tools.directory_research import replay, identify
from tests.tools.test_company_directory import load, row
from tests.tools.test_filing_revenue import sample, intercept, validate_control


def test_jd_route_reuses_existing_interface():
    with patch.object(ra, "run_research_with_meta", return_value=({}, {})) as call:
        plan, result = replay(CompanyDirectory.examples(), "JD.com")
        assert result == ({}, {}) and plan.status == "jd_offline"
        call.assert_called_once_with("JD", mode="offline")


def test_unauthorized_cases_do_not_reach_collectors(tmp_path):
    d = CompanyDirectory.examples()
    with patch.object(ra, "run_research_with_meta", side_effect=AssertionError("JD called")), \
         patch.object(fr, "revenue_only", side_effect=AssertionError("candidate called")):
        for query, status in (("Apple", "directory_only"), ("MSFT", "directory_only"),
                              ("BABA", "candidate_only"), ("Dada", "unknown"), ("", "invalid")):
            plan, result = replay(d, query)
            assert result is None and plan.status == status
        assert replay(d, "Alibaba", ticker="BIDU", allow_candidates=True)[1] is None
        assert identify(d, "BABA", "BIDU").status == "identity_conflict"
        assert replay(d, "BIDU", allow_candidates="false")[1] is None
        assert replay(d, "AAPL", allow_candidates=True)[1] is None
        bad = load(tmp_path, {"0": row("BABA", 42, "Alibaba Group Holding Limited")})
        assert replay(bad, "BABA", allow_candidates=True)[0].status == "identity_conflict"
        bad = load(tmp_path, {"0": row("JD", 1549802, "Unrelated")})
        assert replay(bad, "JD")[0].status == "identity_conflict"
        ambiguous = load(tmp_path, {"0": row("JD", 1549802, "JD.com, Inc."), "1": row("JD", 1)})
        assert replay(ambiguous, "JD")[0].status == "ambiguous"
        assert replay(ambiguous, "JD.com")[0].status == "identity_conflict"


def test_candidate_round_trip_through_directory(tmp_path, monkeypatch):
    monkeypatch.setenv("EDGAR_CACHE_DIR", str(tmp_path / "replay"))
    monkeypatch.delenv("SEC_UA", raising=False)
    d = load(tmp_path, {"0": row("BABA", 1577552, "Alibaba Group Holding Limited"),
                        "1": row("BIDU", 1329099, "Baidu, Inc.")})
    with patch.object(ra, "build_ownership_result_cached", side_effect=AssertionError("JD ownership")):
        for p, alias, ticker in ((fr.ALIBABA, "Alibaba", "BABA"), (fr.BAIDU, "Baidu", "BIDU")):
            with intercept(p, *sample(p)):
                original, metadata = fr.collect(p, mode="refresh", content_class="synthetic")
            with patch.object(fr.edgar, "get_submissions", side_effect=AssertionError("network")), \
                 patch.object(fr.edgar, "get_companyfacts", side_effect=AssertionError("network")):
                for query in (ticker.lower(), alias, p.name):
                    plan, (result, meta) = replay(d, query, allow_candidates=True, content_class="synthetic")
                    assert plan.status == "candidate_only" and plan.identity.cik == str(p.cik).zfill(10)
                    assert result == original and meta["origin"] == "cache"
                    assert meta["retrieved_at_utc"] == metadata["retrieved_at_utc"]
                    assert meta["coverage"] == {"ownership_usable": 0, "revenue_available": True}
                    validate_control(p, result)
                _, (missing, coverage) = replay(d, ticker, allow_candidates=True)
                assert not missing["sources"] and not coverage["by_source"]  # no synthetic fallback


def test_no_implicit_new_aliases():
    with patch.object(ra, "build_result_cached", side_effect=AssertionError("JD data")), \
         patch.object(ra, "build_ownership_result_cached", side_effect=AssertionError("JD ownership")):
        for name in ("BABA", "Alibaba", "AAPL", "BIDU", "Baidu"):
            assert ra.run_research_with_meta(name, mode="offline")[1] is None
