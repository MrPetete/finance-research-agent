
"""Focused review acceptance checks for v4_FINAL. ALL evidence is SYNTHETIC.
No production code is replaced. Fetching and the standalone cache's collector
are stubbed only to supply synthetic inputs; run with ../run_review.py.
"""
import copy
import importlib.util
import json
from pathlib import Path

import pytest
from src.tools import html_extractor as hx
from src.tools import ownership_collector as oc
from src.tools import ownership_cache as cache

TID = "walmart_dada_2024_09"
JD = (
    "In September 2024, we acquired the Dada ordinary shares held by Walmart, "
    "and our ownership in Dada increased to 63.2% of Dada's issued and outstanding ordinary shares."
)
DADA = (
    "Dada Nexus Limited is the Company. On September 16, 2024, JD.com "
    "beneficially owned approximately 63.2% of the Company's total ordinary shares "
    "after buying Dada shares from Walmart."
)

def collect(monkeypatch, filing=None, text=None):
    mapping = {hx.FILINGS["S01"]["url"]: JD, hx.FILINGS["S02"]["url"]: DADA}
    if filing is not None:
        mapping[hx.FILINGS[filing]["url"]] = text
    monkeypatch.setattr(hx, "fetch_text", lambda url: mapping[url])
    monkeypatch.setattr(oc.time, "sleep", lambda *_: None)
    return oc.build_result(content_class="synthetic")

def test_jd_month_precision_positive(monkeypatch):
    raw = collect(monkeypatch)["raw_data"][0]
    assert raw["value"] == 63.2 and raw["error"] is None, raw
    assert raw["event_date"] == "2024-09" and raw["transaction_id"] == TID, raw

def test_dada_jd_dot_com_positive(monkeypatch):
    raw = collect(monkeypatch)["raw_data"][1]
    assert raw["value"] == 63.2 and raw["error"] is None, raw
    assert raw["event_date"] == "2024-09-16" and raw["transaction_id"] == TID, raw

def test_acquirer_mention_does_not_make_another_owner_jd(monkeypatch):
    text = JD.replace("and our ownership in Dada", "while Alibaba's ownership in Dada")
    raw = collect(monkeypatch, "S01", text)["raw_data"][0]
    assert raw["value"] is None and raw["error"], raw
    assert not raw.get("transaction_id"), raw

def test_voting_percentage_is_not_ordinary_share_ownership(monkeypatch):
    text = JD.replace(
        "of Dada's issued and outstanding ordinary shares",
        "of voting rights, not of issued and outstanding ordinary shares",
    )
    raw = collect(monkeypatch, "S01", text)["raw_data"][0]
    assert raw["value"] is None and raw["error"], raw
    assert not raw.get("transaction_id"), raw

def test_conflicting_qualifying_claims_fail_closed(monkeypatch):
    text = JD + " " + JD.replace("63.2%", "70.0%")
    raw = collect(monkeypatch, "S01", text)["raw_data"][0]
    assert raw["value"] is None and raw["error"], raw

def test_jd_later_qualifying_match_not_just_first(monkeypatch):
    earlier = JD.replace("September 2024", "September 2022").replace("63.2%", "52%")
    text = earlier + " " + ("Unrelated operating discussion. " * 25) + JD
    raw = collect(monkeypatch, "S01", text)["raw_data"][0]
    assert raw["value"] == 63.2 and raw["error"] is None, raw
    assert raw["event_date"] == "2024-09", raw

def test_excerpt_retains_supporting_transaction_and_date(monkeypatch):
    text = JD.replace(
        "Walmart, and",
        "Walmart, pursuant to an agreement containing customary closing conditions "
        "and other standard contractual provisions, and",
    )
    raw = collect(monkeypatch, "S01", text)["raw_data"][0]
    assert raw["value"] == 63.2 and raw["error"] is None, raw
    assert "63.2%" in raw["excerpt"], raw
    assert "Walmart" in raw["excerpt"] and "September 2024" in raw["excerpt"], raw

@pytest.fixture
def independent_snapshot(monkeypatch, tmp_path):
    # Reuse the submitted cache unit fixture, not the broken extraction path.
    fixture_path = Path(hx.__file__).resolve().parents[2] / "tests/tools/test_ownership_cache.py"
    spec = importlib.util.spec_from_file_location("review_submitted_cache_fixture", fixture_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module._result("synthetic")
    result["sources"][0]["event_date"] = result["raw_data"][0]["event_date"] = "2024-09"
    monkeypatch.setenv("OWNERSHIP_CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(oc, "build_result", lambda *a, **kw: copy.deepcopy(result))
    actual, meta = cache.build_result_cached(content_class="synthetic", mode="refresh")
    path = Path(meta["cache_path"])
    assert actual == result and path.is_file(), "Valid snapshot is a prerequisite, not a test result."
    return result, path, meta

def test_cache_replay_preserves_month_day_and_transaction(independent_snapshot, monkeypatch):
    result, _, first_meta = independent_snapshot
    def forbidden(*a, **kw):
        pytest.fail("Offline attempted collection")
    monkeypatch.setattr(oc, "build_result", forbidden)
    replay, meta = cache.build_result_cached(content_class="synthetic", mode="offline")
    assert replay == result and meta["origin"] == "cache"
    assert meta["retrieved_at_utc"] == first_meta["retrieved_at_utc"]

def test_cache_enforces_full_filing_source_id(independent_snapshot):
    _, path, _ = independent_snapshot
    envelope = json.loads(path.read_text())
    envelope["result"]["sources"][0]["source_id"] = "S01"
    envelope["result"]["raw_data"][0]["source_id"] = "S01"
    path.write_text(json.dumps(envelope))
    with pytest.raises(cache.CacheMiss):
        cache.build_result_cached(content_class="synthetic", mode="offline")

def test_error_refresh_keeps_previous_snapshot(independent_snapshot, monkeypatch):
    result, path, _ = independent_snapshot
    original = path.read_bytes()
    broken = copy.deepcopy(result)
    broken["raw_data"][0].update(value=70.0, error="ambiguous_event")
    monkeypatch.setattr(oc, "build_result", lambda *a, **kw: broken)
    try:
        cache.build_result_cached(content_class="synthetic", mode="refresh")
    except (ValueError, cache.CacheMiss):
        pass
    assert path.read_bytes() == original
    replay, _ = cache.build_result_cached(content_class="synthetic", mode="offline")
    assert replay == result
