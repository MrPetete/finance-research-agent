"""H1 tests for the cached revenue and ownership boundaries."""
from copy import deepcopy
from urllib.error import URLError
from unittest.mock import Mock

import pytest

from src.agents import research_agent
from src.tools import edgar_cache, ownership_cache
from src.tools.sec_ua import SecUserAgentError

TS1 = "2026-12-20T08:00:00+00:00"
TS2 = "2026-12-21T10:40:14+00:00"
JD = "html:0001193125-25-083473"
DADA = "html:0001104659-24-100255"


def _sample():
    rev = {"company": "JD.com, Inc.", "sources": [{
        "source_id": "S01", "publisher": "Synthetic JD", "document_type": "20-F",
        "content_class": "synthetic", "retrieved_at": "2026-12-20",
        "origin_id": "edgar:20f:" + JD[5:], "accession_number": JD[5:],
        "url": "https://example.invalid/revenue", "filing_date": "2025-04-17",
    }], "raw_data": [{
        "source_id": "S01", "accession_number": JD[5:], "metric": "Revenue",
        "unit": "CNY", "value": 123456789, "fiscal_year_end": "2024-12-31",
        "error": None,
    }]}
    own = {"company": "JD.com, Inc.", "sources": [], "raw_data": []}
    for sid, form, event, value in [(JD, "20-F", "2024-09", 61.5),
                                    (DADA, "6-K", "2024-09-16", 61.5)]:
        own["sources"].append({
            "source_id": sid, "publisher": "JD.com, Inc." if sid == JD else "Dada Nexus Limited",
            "accession_number": sid[5:], "document_type": form, "event_date": event,
            "content_class": "synthetic", "retrieved_at": "2026-12-21",
            "origin_id": "edgar:" + form.lower().replace("-", "") + ":" + sid[5:],
            "url": "https://example.invalid/" + sid[5:],
        })
        own["raw_data"].append({
            "source_id": sid, "metric": "jd_ownership_pct_of_dada", "unit": "percent",
            "transaction_id": "walmart_dada_2024_09", "event_date": event, "error": None,
            "accession_number": sid[5:], "value": value,
            "excerpt": f"[OWNERSHIP] Synthetic ownership of {value}% in September 2024.",
        })
    return rev, own


@pytest.fixture
def pair(monkeypatch):
    rev, own = _sample()
    calls = []
    for name, result, stamp in [("build_result_cached", rev, TS1),
                                ("build_ownership_result_cached", own, TS2)]:
        meta = {"origin": "cache", "retrieved_at_utc": stamp,
                "cache_path": "private", "cache_error": "private"}
        call = Mock(return_value=(result, meta))
        monkeypatch.setattr(research_agent, name, call)
        calls.append(call)
    return calls


def _fail(point):
    point.update(value=None, error="synthetic extraction failure")
    if "transaction_id" in point:
        point["transaction_id"] = None


@pytest.fixture
def mock_revenue_success(monkeypatch):
    monkeypatch.setattr(research_agent, "build_result_cached",
                        lambda **kw: (_sample()[0], {"origin": "cache", "retrieved_at_utc": TS1}))


@pytest.fixture
def mock_ownership_success(monkeypatch):
    monkeypatch.setattr(research_agent, "build_ownership_result_cached",
                        lambda **kw: (_sample()[1], {"origin": "cache", "retrieved_at_utc": TS2}))


def test_complete_success_three_sources(mock_revenue_success, mock_ownership_success):
    """Both collectors succeed - three sources and three raw records."""
    result, meta = research_agent.run_research_with_meta("JD.com")

    assert result["company"] == "JD.com, Inc."
    assert len(result["sources"]) == 3
    assert len(result["raw_data"]) == 3

    # Stable order: revenue first
    assert result["raw_data"][0]["metric"] == "Revenue"
    assert result["raw_data"][1]["metric"] == "jd_ownership_pct_of_dada"
    assert result["raw_data"][2]["metric"] == "jd_ownership_pct_of_dada"


def test_result_schema_exact_keys(mock_revenue_success, mock_ownership_success):
    """Result has exactly company/sources/raw_data."""
    result, meta = research_agent.run_research_with_meta("JD.com")

    assert set(result.keys()) == {"company", "sources", "raw_data"}


def test_unique_source_ids(mock_revenue_success, mock_ownership_success):
    """All source IDs are unique."""
    result, meta = research_agent.run_research_with_meta("JD.com")

    source_ids = [s["source_id"] for s in result["sources"]]
    assert len(source_ids) == len(set(source_ids))


def test_jd_aliases(mock_revenue_success, mock_ownership_success):
    """All JD aliases work."""
    for alias in ["JD", "jd.com", "JD.com, Inc.", "  JD  ", "JD.COM"]:
        result, meta = research_agent.run_research_with_meta(alias)
        assert result["company"] == "JD.com, Inc."
        assert len(result["sources"]) == 3


def test_unsupported_company_no_collectors():
    """Unsupported company invokes neither collector."""
    result, meta = research_agent.run_research_with_meta("Apple Inc.")

    assert result == {"company": "Apple Inc.", "sources": [], "raw_data": []}
    assert meta is None


def test_run_research_returns_result_only(mock_revenue_success, mock_ownership_success):
    """run_research returns only result component."""
    result = research_agent.run_research("JD.com")

    assert isinstance(result, dict)
    assert "company" in result
    assert "sources" in result
    assert "raw_data" in result


def test_mode_explicit_overrides(mock_revenue_success, mock_ownership_success, monkeypatch):
    """Explicit mode overrides environment."""
    monkeypatch.setenv("EDGAR_CACHE_MODE", "refresh")

    result, meta = research_agent.run_research_with_meta("JD", mode="offline")

    assert meta["mode"] == "offline"


def test_mode_environment_overrides_default(mock_revenue_success, mock_ownership_success, monkeypatch):
    """Environment mode overrides default auto."""
    monkeypatch.setenv("EDGAR_CACHE_MODE", "refresh")

    result, meta = research_agent.run_research_with_meta("JD")

    assert meta["mode"] == "refresh"


def test_mode_default_auto(mock_revenue_success, mock_ownership_success, monkeypatch):
    """Default mode is auto."""
    monkeypatch.delenv("EDGAR_CACHE_MODE", raising=False)

    result, meta = research_agent.run_research_with_meta("JD")

    assert meta["mode"] == "auto"


def test_provenance_both_cached_same_timestamp(pair):
    pair[1].return_value[1]["retrieved_at_utc"] = TS1
    _, meta = research_agent.run_research_with_meta("JD")
    assert meta["origin"] == "cache"
    assert len(meta["by_source"]) == 3
    assert meta["retrieved_at_utc"] == TS1


def test_provenance_mixed_origin(pair):
    pair[0].return_value[1]["origin"] = "live"
    _, meta = research_agent.run_research_with_meta("JD")
    assert meta["origin"] == "mixed"
    assert meta["retrieved_at_utc"] is None


def test_revenue_only_success(mock_revenue_success, monkeypatch):
    """Revenue succeeds, ownership unavailable."""
    from src.tools.ownership_cache import CacheMiss

    def mock_own_fail(company_name, content_class, mode):
        raise CacheMiss("offline")

    monkeypatch.setattr("src.agents.research_agent.build_ownership_result_cached", mock_own_fail)

    result, meta = research_agent.run_research_with_meta("JD")

    assert len(result["raw_data"]) == 1
    assert result["raw_data"][0]["metric"] == "Revenue"
    assert meta["coverage"]["revenue_available"] is True
    assert meta["coverage"]["ownership_usable"] == 0


def test_ownership_only_success(mock_ownership_success, monkeypatch):
    """Ownership succeeds, revenue unavailable."""
    from src.tools.edgar_cache import CacheMiss

    def mock_rev_fail(company_name, cik_int, tag, unit, fiscal_year_end, metric, mode):
        raise CacheMiss("offline", None)

    monkeypatch.setattr("src.agents.research_agent.build_result_cached", mock_rev_fail)

    result, meta = research_agent.run_research_with_meta("JD")

    assert len(result["raw_data"]) == 2
    assert all(r["metric"] == "jd_ownership_pct_of_dada" for r in result["raw_data"])
    assert meta["coverage"]["revenue_available"] is False
    assert meta["coverage"]["ownership_usable"] == 2


def test_both_unavailable(monkeypatch):
    """Both collectors unavailable."""
    from src.tools.edgar_cache import CacheMiss as RevCacheMiss
    from src.tools.ownership_cache import CacheMiss as OwnCacheMiss

    def mock_rev_fail(*args, **kwargs):
        raise RevCacheMiss("offline", None)

    def mock_own_fail(*args, **kwargs):
        raise OwnCacheMiss("offline")

    monkeypatch.setattr("src.agents.research_agent.build_result_cached", mock_rev_fail)
    monkeypatch.setattr("src.agents.research_agent.build_ownership_result_cached", mock_own_fail)

    result, meta = research_agent.run_research_with_meta("JD")

    assert result["company"] == "JD.com, Inc."
    assert result["sources"] == []
    assert result["raw_data"] == []
    assert meta["origin"] is None
    assert meta["coverage"]["revenue_available"] is False
    assert meta["coverage"]["ownership_usable"] == 0


def test_ownership_disagreement_preserved(pair):
    for point, number in zip(pair[1].return_value[0]["raw_data"], [60.0, 65.0]):
        point.update(value=number, excerpt=f"[OWNERSHIP] Synthetic claim of {number}%.")
    result, meta = research_agent.run_research_with_meta("JD")

    # Both values preserved unchanged
    own_values = [r["value"] for r in result["raw_data"] if r["metric"] == "jd_ownership_pct_of_dada"]
    assert own_values == [60.0, 65.0]
    assert meta["coverage"]["ownership_usable"] == 2


def test_single_usable_ownership_excludes_failed(pair):
    _fail(pair[1].return_value[0]["raw_data"][1])
    result, meta = research_agent.run_research_with_meta("JD")
    assert result["raw_data"][2]["error"]
    assert DADA not in meta["by_source"]

    # Both records preserved in raw_data
    assert len(result["raw_data"]) == 3  # revenue + 2 ownership

    # Only usable in coverage and by_source
    assert meta["coverage"]["ownership_usable"] == 1
    assert len(meta["by_source"]) == 2  # revenue + 1 usable ownership


@pytest.mark.parametrize("bad", ["revenue", "ownership", "both"])
def test_unusable_live_results_do_not_affect_summary(pair, bad):
    for name, call in zip(["revenue", "ownership"], pair):
        if bad in (name, "both"):
            result, meta = call.return_value
            meta["origin"] = "live"
            for point in result["raw_data"]:
                _fail(point)
    result, meta = research_agent.run_research_with_meta("JD")
    assert len(result["raw_data"]) == 3
    assert set(meta["by_source"]) == {"revenue": {JD, DADA}, "ownership": {"S01"},
                                     "both": set()}[bad]
    assert meta["origin"] == (None if bad == "both" else "cache")
    assert meta["retrieved_at_utc"] == {"revenue": TS2, "ownership": TS1, "both": None}[bad]


@pytest.mark.parametrize("index", [0, 1])
@pytest.mark.parametrize("failure", [URLError("offline"), TimeoutError(), SecUserAgentError()])
def test_expected_outage_preserves_other_collector(pair, index, failure):
    pair[index].side_effect = failure
    result, meta = research_agent.run_research_with_meta("JD")
    assert result == pair[1-index].return_value[0]
    assert meta["coverage"] == {"revenue_available": index == 1,
                                "ownership_usable": 2 if index == 0 else 0}
    assert [call.call_count for call in pair] == [1, 1]


@pytest.mark.parametrize("index", [0, 1])
def test_programming_error_propagates(pair, index):
    pair[index].side_effect = AssertionError("unexpected")
    with pytest.raises(AssertionError, match="unexpected"):
        research_agent.run_research_with_meta("JD")


@pytest.mark.parametrize("change", ["dangling", "wrong_collector", "dup_rev", "dup_own",
                                    "duplicate_point", "missing_transaction", "bad_date",
                                    "wrong_fy", "missing_origin", "wrong_accession"])
def test_broken_evidence_fails_explicitly(pair, change):
    rev, own = [c.return_value[0] for c in pair]
    if change == "dangling":
        own["raw_data"][0]["source_id"] = "orphan"
    if change == "wrong_collector":
        own["raw_data"][0]["source_id"] = "S01"
    if change == "dup_rev":
        rev["sources"] *= 2
    if change == "dup_own":
        own["sources"][0]["source_id"] = "S01"
    if change == "duplicate_point":
        own["raw_data"].append(deepcopy(own["raw_data"][0]))
    if change == "missing_transaction":
        own["raw_data"][1]["transaction_id"] = None
    if change == "bad_date":
        own["raw_data"][1]["event_date"] = "not-a-date"
    if change == "wrong_fy":
        rev["raw_data"][0]["fiscal_year_end"] = "2025-12-31"
    if change == "missing_origin":
        del own["sources"][1]["origin_id"]
    if change == "wrong_accession":
        own["raw_data"][0]["accession_number"] = DADA[5:]
    with pytest.raises(ValueError):
        research_agent.run_research_with_meta("JD")


def test_count_distinct_ownership_origins(pair):
    src = pair[1].return_value[0]["sources"]
    src[1]["origin_id"] = src[0]["origin_id"]
    _, meta = research_agent.run_research_with_meta("JD")
    assert meta["coverage"] == {"revenue_available": True, "ownership_usable": 1}


@pytest.mark.parametrize("value", [True, float("nan"), float("inf"), -1, 101])
def test_invalid_ownership_never_reaches_verifier(pair, value):
    pair[1].return_value[0]["raw_data"][0]["value"] = value
    with pytest.raises(ValueError):
        research_agent.run_research("JD")


@pytest.mark.parametrize("mode", ["", "invalid"])
def test_bad_mode_rejected_before_io(pair, mode):
    with pytest.raises(ValueError):
        research_agent.run_research_with_meta("JD", mode=mode)
    assert not any(c.called for c in pair)


@pytest.mark.parametrize("explicit,env,resolved", [
    ("offline", "refresh", "offline"), (None, "refresh", "refresh"), (None, None, "auto")
])
def test_both_collectors_get_exact_mode_and_parameters(pair, monkeypatch, explicit, env, resolved):
    if env is None:
        monkeypatch.delenv("EDGAR_CACHE_MODE", raising=False)
    else:
        monkeypatch.setenv("EDGAR_CACHE_MODE", env)
    _, meta = research_agent.run_research_with_meta("  jD.CoM  ", mode=explicit)
    assert meta["mode"] == resolved
    pair[0].assert_called_once_with(company_name="JD.com, Inc.", cik_int=1549802,
                                   tag="RevenueFromContractWithCustomerExcludingAssessedTax",
                                   unit="CNY", fiscal_year_end="2024-12-31",
                                   metric="Revenue", mode=resolved)
    pair[1].assert_called_once_with(company_name="JD.com, Inc.", content_class="real", mode=resolved)


@pytest.mark.parametrize("r,o,t,expected,stamp", [
    ("cache", "cache", TS1, "cache", TS1),
    ("live", "live", TS1, "live", TS1),
    ("cache", "cache", TS2, "cache", None),
    ("live", "live", TS2, "live", None),
    ("live", "cache", TS1, "mixed", None),
    ("cache", "live", TS2, "mixed", None),
])
def test_exact_contract_and_input_preservation(pair, r, o, t, expected, stamp):
    pair[0].return_value[1]["origin"] = r
    pair[1].return_value[1].update(origin=o, retrieved_at_utc=t)
    snapshot = deepcopy([c.return_value for c in pair])
    result, meta = research_agent.run_research_with_meta("JD", mode="auto")
    assert [c.return_value for c in pair] == snapshot
    rev, own = [v[0] for v in snapshot]
    assert result == {"company": "JD.com, Inc.", "sources": rev["sources"] + own["sources"],
                      "raw_data": rev["raw_data"] + own["raw_data"]}
    assert meta == {
        "mode": "auto", "origin": expected, "retrieved_at_utc": stamp,
        "by_source": {
            "S01": {"origin": r, "retrieved_at_utc": TS1},
            JD: {"origin": o, "retrieved_at_utc": t},
            DADA: {"origin": o, "retrieved_at_utc": t},
        },
        "coverage": {"revenue_available": True, "ownership_usable": 2},
    }


def test_real_cache_apis_both_empty_no_fetch(monkeypatch, tmp_path):
    monkeypatch.setenv("EDGAR_CACHE_DIR", str(tmp_path/"rev"))
    monkeypatch.setenv("OWNERSHIP_CACHE_DIR", str(tmp_path/"own"))
    def forbidden(*args, **kwargs):
        pytest.fail("offline called a live collector")
    monkeypatch.setattr(edgar_cache.edgar_collector, "build_result", forbidden)
    monkeypatch.setattr(ownership_cache.ownership_collector, "build_result", forbidden)
    result, meta = research_agent.run_research_with_meta("JD", mode="offline")
    assert result == {"company": "JD.com, Inc.", "sources": [], "raw_data": []}
    assert meta == {"mode": "offline", "by_source": {}, "origin": None,
                    "retrieved_at_utc": None,
                    "coverage": {"revenue_available": False, "ownership_usable": 0}}
    assert not list(tmp_path.rglob("*.json"))


def test_unsupported_does_not_call_either_boundary(pair):
    for company in ("JD Sports Fashion plc", "", "Alibaba", "JD.com, Inc"):
        assert research_agent.run_research_with_meta(company) == (
            {"company": company, "sources": [], "raw_data": []}, None)
    assert not any(c.called for c in pair)


@pytest.mark.parametrize("key,bad", [("origin", "mixed"), ("origin", None),
                                    ("retrieved_at_utc", None), ("retrieved_at_utc", "unknown")])
def test_invalid_provenance_fails_closed(pair, key, bad):
    pair[1].return_value[1][key] = bad
    with pytest.raises(ValueError):
        research_agent.run_research_with_meta("JD")


def test_pair_order_follows_identifiers(pair):
    pair[1].return_value[0]["sources"].reverse()
    result = research_agent.run_research("JD")
    for field in ["sources", "raw_data"]:
        assert [p["source_id"] for p in result[field]] == ["S01", JD, DADA]


def test_unreturned_filing_cannot_be_recovered(monkeypatch, tmp_path):
    """A transport failure aborts the frozen pair collector before it returns."""
    revenue = _sample()[0]
    monkeypatch.setattr(research_agent, "build_result_cached", lambda **kw: (
        revenue, {"origin": "cache", "retrieved_at_utc": TS1}))
    monkeypatch.setenv("OWNERSHIP_CACHE_DIR", str(tmp_path))
    # Exercise the real loop but supply a synthetic first record in memory.
    hx = ownership_cache.ownership_collector.hx
    calls = []
    def fetch(url):
        calls.append(url)
        if len(calls) == 2:
            raise TimeoutError("second response unavailable")
        return "synthetic first response"

    def extract(*args, **kwargs):
        own = _sample()[1]
        return own["sources"][0], own["raw_data"][0]

    monkeypatch.setattr(hx, "RATE_DELAY", 0)
    monkeypatch.setattr(hx, "fetch_text", fetch)
    monkeypatch.setattr(hx, "extract_filing", extract)
    result, meta = research_agent.run_research_with_meta("JD", mode="auto")
    assert calls == [hx.FILINGS[k]["url"] for k in ("S01", "S02")]
    assert result == revenue
    assert meta["coverage"] == {"revenue_available": True, "ownership_usable": 0}
    assert meta["origin"] == "cache" and meta["retrieved_at_utc"] == TS1
    assert not list(tmp_path.rglob("*.json"))
