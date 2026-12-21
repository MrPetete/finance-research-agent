"""Independent adversarial checks for Hans's uploaded W2 v2 patch.
All new evidence inputs below are SYNTHETIC, not statements about JD/Dada.
Run using ../run_review.py so sockets and dotenv are blocked before project imports.
These tests express acceptance requirements; failures expose defects in v2.
"""
import copy
import json
import pytest
from src.tools import html_extractor as hx
from src.tools import ownership_collector as oc
from src.tools import ownership_cache as cache

COMPANY = "JD.com, Inc."
JD_TEXT = (
    "On September 16, 2024, we acquired the Dada shares held by Walmart, "
    "and our ownership in Dada increased to 63.2% of Dada's issued and outstanding ordinary shares."
)
DADA_TEXT = (
    "Dada Nexus Limited is the Company. On September 16, 2024, JD.com "
    "beneficially owned approximately 63.2% of the Company's total ordinary shares "
    "after buying Dada shares from Walmart."
)

def collect(monkeypatch, replacement_key=None, replacement_text=None):
    texts = {hx.FILINGS["S01"]["url"]: JD_TEXT,
             hx.FILINGS["S02"]["url"]: DADA_TEXT}
    if replacement_key:
        texts[hx.FILINGS[replacement_key]["url"]] = replacement_text
    monkeypatch.setattr(hx, "fetch_text", lambda url: texts[url])
    monkeypatch.setattr(oc.time, "sleep", lambda *_: None)
    return oc.build_result(content_class="synthetic")

BAD_TARGETS = [
    ("wrong_year_with_walmart", "S01",
     "In September 2022, we acquired the Dada shares held by Walmart, "
     "and our ownership in Dada increased to 52% of outstanding ordinary shares."),
    ("no_event_date", "S01",
     "We acquired the Dada shares held by Walmart, and our ownership in Dada "
     "increased to 63.2% of outstanding ordinary shares."),
    ("year_end_borrows_nearby_event", "S02",
     "Dada Nexus Limited is the Company. As of December 31, 2024, JD.com "
     "beneficially owned approximately 63.4% of the Company's total ordinary shares. "
     "In September 2024, Walmart sold Dada shares."),
    ("wrong_shareholder", "S01",
     "On September 16, 2024, Alibaba acquired the Dada shares held by Walmart, "
     "and Alibaba's ownership in Dada increased to 63.2% of outstanding ordinary shares."),
    ("wrong_investee_company_alias", "S02",
     "Meituan is the Company in this passage, not Dada. On September 16, 2024, JD.com "
     "beneficially owned approximately 63.2% of the Company's total ordinary shares "
     "after buying Meituan shares from Walmart."),
    ("wrong_share_basis", "S01",
     "On September 16, 2024, we acquired the Dada shares held by Walmart, "
     "and our ownership in Dada increased to 63.2% of voting rights, "
     "not of issued and outstanding ordinary shares."),
    ("issuer_we_is_dada_not_jd", "S02", JD_TEXT),
]

@pytest.mark.parametrize("case,filing,text", BAD_TARGETS, ids=[c[0] for c in BAD_TARGETS])
def test_target_collector_rejects_bad_evidence(monkeypatch, case, filing, text):
    result = collect(monkeypatch, filing, text)
    raw = result["raw_data"][0 if filing == "S01" else 1]
    assert raw["value"] is None and raw["error"], (
        f"{case}: wrongly accepted value={raw['value']!r}, "
        f"event_date={raw['event_date']!r}, error={raw['error']!r}"
    )

def test_conflicting_qualifying_candidates_fail_closed(monkeypatch):
    text = JD_TEXT + " " + JD_TEXT.replace("63.2%", "70.0%")
    raw = collect(monkeypatch, "S01", text)["raw_data"][0]
    assert raw["value"] is None and raw["error"], (
        f"conflicting qualifying claims silently selected {raw['value']!r}"
    )

def test_later_qualifying_candidate_is_examined(monkeypatch):
    irrelevant = (
        "Dada Nexus Limited is the Company. In March 2022, JD.com beneficially owned "
        "approximately 52% of the Company's total ordinary shares. "
    )
    # Keep the earlier historical match beyond the 500-character context window.
    text = irrelevant + ("Unrelated operational discussion. " * 60) + DADA_TEXT
    raw = collect(monkeypatch, "S02", text)["raw_data"][1]
    assert raw["value"] == 63.2 and raw["error"] is None, (
        f"missed later valid candidate: value={raw['value']!r}, error={raw['error']!r}"
    )

def test_metadata_cannot_overrule_explicit_textual_date():
    meta = dict(hx.FILINGS["S01"], event_date="2030-01-01")
    _, raw = hx.extract_filing("synthetic:date-check", meta, JD_TEXT, content_class="synthetic")
    assert raw["value"] is None or raw["event_date"] == "2024-09-16", (
        f"explicit September 16, 2024 text labelled {raw['event_date']!r}"
    )

def test_combined_collector_positive_control(monkeypatch):
    result = collect(monkeypatch)
    assert result["company"] == COMPANY
    assert [r["value"] for r in result["raw_data"]] == [63.2, 63.2]
    expected = ["html:" + hx.FILINGS[k]["accn"] for k in ("S01", "S02")]
    assert [s["source_id"] for s in result["sources"]] == expected
    for source, raw in zip(result["sources"], result["raw_data"]):
        assert source["content_class"] == "synthetic"
        assert raw["source_id"] == source["source_id"]
        assert raw["accession_number"] == source["accession_number"]

@pytest.fixture
def snapshot(monkeypatch, tmp_path):
    result = collect(monkeypatch)
    monkeypatch.setenv("OWNERSHIP_CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(oc, "build_result", lambda *args, **kwargs: copy.deepcopy(result))
    got, meta = cache.build_result_cached(content_class="synthetic", mode="refresh")
    return result, cache.Path(meta["cache_path"])

def corrupt(result, kind):
    source, raw = result["sources"][0], result["raw_data"][0]
    if kind == "nonnull_error":
        raw["error"] = "ambiguous_event"
    elif kind == "missing_raw_event":
        raw.pop("event_date")
    elif kind == "wrong_raw_event":
        raw["event_date"] = "2022-11-01"
    elif kind == "fiscal_year_on_event":
        raw["fiscal_year_end"] = "2024-12-31"
    elif kind == "missing_excerpt":
        raw.pop("excerpt")
    elif kind == "missing_origin_id":
        source.pop("origin_id")
    elif kind == "missing_publisher":
        source.pop("publisher")
    elif kind == "missing_reporting_period":
        source.pop("reporting_period_end")
    elif kind == "wrong_filing_url":
        source["url"] = hx.FILINGS["S02"]["url"]
    elif kind == "wrong_paired_accession":
        source["accession_number"] = raw["accession_number"] = "0001193125-26-999999"
    elif kind == "same_filing_twice":
        result["sources"][1] = copy.deepcopy(source)
        result["raw_data"][1] = copy.deepcopy(raw)
        result["sources"][1]["source_id"] = result["raw_data"][1]["source_id"] = "synthetic:alias"
    elif kind == "invalid_source_event":
        source["event_date"] = "not-a-date"
    elif kind == "negative_percent":
        raw["value"] = -1.0
    elif kind == "over_100_percent":
        raw["value"] = 150.0
    else:
        raise AssertionError("Unknown mutation")

CORRUPTIONS = [
    "nonnull_error", "missing_raw_event", "wrong_raw_event", "fiscal_year_on_event",
    "missing_excerpt", "missing_origin_id", "missing_publisher",
    "missing_reporting_period", "wrong_filing_url", "wrong_paired_accession",
    "same_filing_twice", "invalid_source_event", "negative_percent", "over_100_percent",
]

@pytest.mark.parametrize("kind", CORRUPTIONS)
def test_offline_cache_rejects_unusable_evidence(snapshot, kind):
    _, path = snapshot
    envelope = json.loads(path.read_text())
    before = json.dumps(envelope, sort_keys=True)
    corrupt(envelope["result"], kind)
    assert json.dumps(envelope, sort_keys=True) != before, "Mutation must not be a no-op"
    path.write_text(json.dumps(envelope), encoding="utf-8")
    with pytest.raises(cache.CacheMiss):
        cache.build_result_cached(content_class="synthetic", mode="offline")

def test_failed_refresh_keeps_valid_snapshot_for_nonnull_error(snapshot, monkeypatch):
    result, path = snapshot
    original = path.read_bytes()
    broken = copy.deepcopy(result)
    broken["raw_data"][0].update(value=70.0, error="ambiguous_event")
    monkeypatch.setattr(oc, "build_result", lambda *args, **kwargs: broken)
    try:
        cache.build_result_cached(content_class="synthetic", mode="refresh")
    except (ValueError, cache.CacheMiss):
        pass
    assert path.read_bytes() == original, "failed refresh overwrote a valid snapshot"
    replay, _ = cache.build_result_cached(content_class="synthetic", mode="offline")
    assert replay == result

def test_offline_replay_positive_control(snapshot, monkeypatch):
    result, _ = snapshot
    def never_fetch(*args, **kwargs):
        pytest.fail("Offline tried to collect")
    monkeypatch.setattr(oc, "build_result", never_fetch)
    replay, meta = cache.build_result_cached(content_class="synthetic", mode="offline")
    assert replay == result
    assert meta["origin"] == "cache"
    assert all(s["content_class"] == "synthetic" for s in replay["sources"])
