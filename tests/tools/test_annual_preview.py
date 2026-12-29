"""Synthetic tests for the standalone review adapter. Never load the user's caches."""
import json
from copy import deepcopy
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

from src.agents.verification_agent import run_verification
from src.tools import annual_preview as ap, edgar_cache as ec, filing_revenue as fr
from src.tools import edgar_collector as edgar, ownership_cache as oc
from src.tools.company_directory import CompanyDirectory
from tests.tools.test_filing_revenue import sample, intercept, CONTROL, TAG
from tests.tools.test_ownership_cache import _result

TIME = "2026-12-28T08:00:02+00:00"
NO_PAIRS = {"contradictions": [], "verified_facts": []}


@pytest.fixture
def case(tmp_path, monkeypatch):
    monkeypatch.setenv("EDGAR_CACHE_DIR", str(tmp_path / "rev"))
    monkeypatch.setenv("OWNERSHIP_CACHE_DIR", str(tmp_path / "own"))
    monkeypatch.delenv("SEC_UA", raising=False)
    d = CompanyDirectory.examples()
    v = dict(status="PASS", directory=dict(status="PASS", sha256=d.sha256),
             content_class="synthetic", companies={}, lookups={})
    files = {}
    for ticker, periods in ap.PROFILES.items():
        observations = []
        for sid, p in periods:
            with intercept(p, *sample(p)), patch.object(ec, "datetime", wraps=datetime) as clock, \
                    patch.object(fr, "datetime", wraps=datetime) as fc, patch.object(edgar, "date", wraps=date) as day:
                when = datetime.fromisoformat(TIME)
                clock.now.return_value = fc.now.return_value = when
                day.today.return_value = when.date()
                if ticker == "JD":
                    _, meta = ec.build_result_cached(p.name, p.cik, TAG, "CNY", p.end, metric="Revenue",
                                                      mode="refresh", content_class="synthetic")
                else:
                    _, meta = fr.collect(p, mode="refresh", content_class="synthetic")
            files[sid] = Path(meta["cache_path"])
            observations.append(dict(start=p.start, end=p.end, filing_period_end=p.report_end,
                                     cik=str(p.cik).zfill(10), form="20-F", accession=p.accession,
                                     filing_date=p.filed, url=p.url, currency="CNY", amount=CONTROL[p][-1],
                                     taxonomy="us-gaap", concept=TAG, facts_retrieved_at_utc=TIME,
                                     replay="PASS"))
        v["companies"][ticker] = dict(issues=[], report_citations="PASS", false_comparisons=0,
                                      observations=observations)
        v["lookups"][ticker] = dict(status="matched", ticker=ticker, cik=d.resolve_ticker(ticker).cik,
                                    revenue_period_ends=[p.end for _, p in periods])
    summary = dict(status="PASS", current=True, sec_requests=7, retry_count=0, failure=None,
                   refs_before={"dev": "fixture"}, refs_after={"dev": "fixture"},
                   offline_repeat_identical=True, validation=v)
    key = dict(company_name=fr.JD24.name, content_class="synthetic")
    oc._write(oc._path(key), dict(key=key, result=_result("synthetic"),
                                  retrieved_at_utc="2025-01-01T00:00:00+00:00"))
    def view(q, ticker=None, own=False):
        return ap.preview(d, q, ticker, content_class="synthetic", summary=summary, include_ownership=own)
    with patch.object(edgar, "get_submissions", side_effect=AssertionError), \
            patch.object(edgar, "get_companyfacts", side_effect=AssertionError):
        yield view, summary, files


def test_jd_replay_across_china_midnight(case):
    view, summary, files = case
    local = datetime.fromisoformat("2026-12-28T01:00:00+08:00")
    utc = local.astimezone(timezone.utc)
    stamp = "2026-12-27T17:00:00+00:00"
    controls = summary["validation"]["companies"]["JD"]["observations"]
    for (sid, p), control in zip(ap.PROFILES["JD"], controls, strict=True):
        control["facts_retrieved_at_utc"] = stamp
        with intercept(p, *sample(p)), patch.object(edgar, "date", wraps=date) as day, \
                patch.object(ec, "datetime", wraps=datetime) as clock:
            day.today.return_value = local.date()
            clock.now.return_value = utc
            result, meta = ec.build_result_cached(p.name, p.cik, TAG, "CNY", p.end, metric="Revenue",
                                                   mode="refresh", content_class="synthetic")
            clock.now.assert_called_once_with(timezone.utc)
        assert meta["retrieved_at_utc"] == stamp and Path(meta["cache_path"]) == files[sid]
        assert result["sources"][0]["url"] == p.url
    item = view("JD")
    assert item["lookup"]["revenue_period_ends"] == [fr.JD24.end, fr.JD25.end]
    for source in item["result"]["sources"]:
        assert source["retrieved_at"] == "2026-12-27"
        assert item["meta"]["by_source"][source["source_id"]] == dict(origin="cache", retrieved_at_utc=stamp)


def test_jd_legacy_local_date_requires_rebuild(case):
    view, _, files = case
    path = files["S01"]
    entry = json.loads(path.read_bytes())
    entry.pop("jd_sha256")
    entry["result"]["sources"][0]["retrieved_at"] = "2026-12-29"
    path.write_text(json.dumps(entry), encoding="utf-8")
    before = path.read_bytes()
    with pytest.raises(ValueError, match="Replay does not match reviewed evidence"):
        view("JD")
    assert path.read_bytes() == before


def test_combined_jd(case):
    view, _, files = case
    before = {k: (f.read_bytes(), f.stat().st_mtime_ns) for k, f in files.items()}
    item = view("JD.com", own=True)
    r, m = item["result"], item["meta"]
    assert item["lookup"]["revenue_period_ends"] == ["2024-12-31", "2025-12-31"]
    assert item["lookup"]["ownership_comparison_supported"] and item["lookup"]["analysis_supported"]
    assert [s["source_id"] for s in r["sources"]] == [a["source_id"] for a in r["raw_data"]] == list(m["by_source"])
    assert len(m["by_source"]) == 4 and m["retrieved_at_utc"] is None
    assert m["coverage"] == dict(revenue_available=True, ownership_usable=2)
    assert m["by_source"]["S01"] == m["by_source"]["S02"] == dict(origin="cache", retrieved_at_utc=TIME)
    for (sid, p), s, a in zip(ap.PROFILES["JD"], r["sources"], r["raw_data"]):
        assert s["origin_id"] == "edgar:20f:" + p.accession and s["source_id"] == sid
        assert s["reporting_period_end"] == p.report_end and s["url"] == p.url
        assert a["fiscal_year_start"] == p.start and a["fiscal_year_end"] == p.end
        assert a["value"] == CONTROL[p][-1] and a["unit"] == s["currency"] == "CNY"
    checked = run_verification(r)
    agreement, = checked["verified_facts"]
    assert agreement["values"] == [63.2, 63.2] and not checked["contradictions"]
    assert before == {k: (f.read_bytes(), f.stat().st_mtime_ns) for k, f in files.items()}


def test_period_and_origin_are_separate_controls(case):
    view, _, _ = case
    r = view("JD")["result"]
    assert run_verification(r) == NO_PAIRS
    other = deepcopy(r)
    # Manipulate only the verifier input, never a cache or reviewed observation.
    other["sources"][1]["origin_id"] = "second-fixture"
    assert run_verification(other) == NO_PAIRS
    for pair in (r, other):
        pair["raw_data"][1].update(fiscal_year_start=fr.JD24.start, fiscal_year_end=fr.JD24.end)
    assert run_verification(r) == NO_PAIRS
    assert len(run_verification(other)["contradictions"]) == 1
    other["sources"][1]["source_id"] = "S01"
    with pytest.raises(ValueError, match="duplicate"):
        run_verification(other)


@pytest.mark.parametrize("missing,remaining", [("S01","S02"),("S02","S01")])
def test_stable_partial_ids(case, missing, remaining):
    view, _, files = case
    files[missing].unlink()
    item = view("JD")
    assert list(item["meta"]["by_source"]) == [remaining]
    assert item["meta"]["coverage"] == dict(revenue_available=True, ownership_usable=0)
    assert len(item["lookup"]["revenue_period_ends"]) == 1
    files[remaining].unlink()
    assert not view("JD")["lookup"]["analysis_supported"]
    assert view("JD", own=True)["meta"]["coverage"] == dict(revenue_available=False, ownership_usable=2)


@pytest.mark.parametrize("q,sid,p", [("Alibaba","S03",fr.ALIBABA),("BIDU","S04",fr.BAIDU)])
def test_single_filing(case, q, sid, p):
    view, _, files = case
    with patch.object(oc, "build_result_cached", side_effect=AssertionError):
        item = view(q, own=True)
        assert item["lookup"]["analysis_supported"] and not item["lookup"]["ownership_comparison_supported"]
        assert item["lookup"]["revenue_period_ends"] == [p.end]
        assert item["result"]["sources"][0]["url"] == p.url
        assert item["result"]["raw_data"][0]["value"] == CONTROL[p][-1]
        assert list(item["meta"]["by_source"]) == [sid]
        assert run_verification(item["result"]) == NO_PAIRS
        files[sid].write_text("{}", encoding="utf8")
        assert not view(q)["lookup"]["analysis_supported"]


def test_identity_only(case):
    view, _, _ = case
    with patch.object(ap, "_row", side_effect=AssertionError), \
            patch.object(oc, "build_result_cached", side_effect=AssertionError):
        for q, hint in (("Apple", None), ("Dada", None), ("BABA", "BIDU"), ("", None)):
            item = view(q, hint, True)
            assert not item["lookup"]["analysis_supported"] and item["meta"] is None
            assert not item["result"]["raw_data"] and item["lookup"]["revenue_period_ends"] == []
        assert view("AAPL")["lookup"]["cik"] == "0000320193"
        assert view("Apple")["lookup"]["ticker"] == "AAPL"
        assert view("BABA", "BIDU")["lookup"]["cik"] is None


@pytest.mark.parametrize("key,value", [("status","REVIEW"),("offline_repeat_identical",False),
                                       ("current",False),("sec_requests",6),("retry_count",1)])
def test_unreviewed(case, key, value):
    view, summary, _ = case
    summary[key] = value
    with patch.object(ap, "_row", side_effect=AssertionError):
        assert not view("BABA")["lookup"]["analysis_supported"]


@pytest.mark.parametrize("field", ["amount","accession","url","concept","start","facts_retrieved_at_utc","cik"])
def test_no_mixed_evidence(case, field):
    view, summary, _ = case
    summary["validation"]["companies"]["JD"]["observations"][1][field] = "mismatch"
    with pytest.raises(ValueError, match="reviewed evidence"):
        view("JD")


def test_stale_directory_and_wrong_kind(case):
    view, summary, _ = case
    v = summary["validation"]
    v["content_class"] = "real"
    assert not view("JD")["lookup"]["analysis_supported"]
    v["content_class"] = "synthetic"
    v["directory"]["sha256"] = "wrong"
    assert not view("BIDU")["lookup"]["analysis_supported"]
