"""Offline tests for the HTML ownership cache: no network, no SEC_UA."""
import copy, json, pytest
from datetime import datetime, timezone
from src.tools import ownership_cache as ocache


COMPANY = "JD.com, Inc."


def _result(cc="real"):
    """Two-filing synthetic result."""
    return {
        "company": COMPANY,
        "sources": [
            {
                "source_id": "html:0001193125-25-083473",
                "origin_id": "edgar:20f:0001193125-25-083473",
                "publisher": "JD.com, Inc.",
                "document_type": "20-F",
                "accession_number": "0001193125-25-083473",
                "filing_date": "2025-04-17",
                "reporting_period_end": "2024-12-31",
                "event_date": "2024-09-16",
                "currency": None,
                "url": "https://www.sec.gov/Archives/edgar/data/1549802/000119312525083473/d871796d20f.htm",
                "content_class": cc,
                "acquisition_mode": "edgar-htm",
                "use_basis": "SEC EDGAR public filing content, free to reuse (SEC webmaster FAQ).",
                "retrieved_at": "2025-01-01",
            },
            {
                "source_id": "html:0001104659-24-100255",
                "origin_id": "edgar:6k:0001104659-24-100255",
                "publisher": "Dada Nexus Limited",
                "document_type": "6-K",
                "accession_number": "0001104659-24-100255",
                "filing_date": "2024-09-16",
                "reporting_period_end": "2024-09-16",
                "event_date": "2024-09-16",
                "currency": None,
                "url": "https://www.sec.gov/Archives/edgar/data/1793862/000110465924100255/tm2424104d1_6k.htm",
                "content_class": cc,
                "acquisition_mode": "edgar-htm",
                "use_basis": "SEC EDGAR public filing content, free to reuse (SEC webmaster FAQ).",
                "retrieved_at": "2025-01-01",
            },
        ],
        "raw_data": [
            {
                "source_id": "html:0001193125-25-083473",
                "accession_number": "0001193125-25-083473",
                "extraction_method": "html-regex",
                "metric": "jd_ownership_pct_of_dada",
                "value": 63.2,
                "unit": "percent",
                "event_date": "2024-09-16",
                "transaction_id": "walmart_dada_2024_09",
                "error": None,
                "excerpt": "...ownership in Dada increased to 63.2%...",
            },
            {
                "source_id": "html:0001104659-24-100255",
                "accession_number": "0001104659-24-100255",
                "extraction_method": "html-regex",
                "metric": "jd_ownership_pct_of_dada",
                "value": 63.2,
                "unit": "percent",
                "event_date": "2024-09-16",
                "transaction_id": "walmart_dada_2024_09",
                "error": None,
                "excerpt": "...beneficially owned approximately 63.2% of the Company's...",
            },
        ],
    }


@pytest.fixture
def live(monkeypatch, tmp_path):
    monkeypatch.setenv("OWNERSHIP_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("SEC_UA", raising=False)
    st = {"calls": 0, "fail": None, "result": None}
    
    def fake(company_name, content_class="real"):
        st["calls"] += 1
        if st["fail"]:
            raise st["fail"]
        return copy.deepcopy(st["result"]) if st["result"] else _result(content_class)
    
    monkeypatch.setattr(ocache.ownership_collector, "build_result", fake)
    return st


def _no_network(monkeypatch):
    monkeypatch.setattr(ocache.ownership_collector, "build_result", 
                       lambda *a, **k: pytest.fail("network used"))


def test_replay_preserves_original_timestamps(live, monkeypatch):
    r1, m1 = ocache.build_result_cached(COMPANY)
    _no_network(monkeypatch)
    
    class Later(datetime):
        @classmethod
        def now(cls, tz=None): return datetime(2030, 1, 1, tzinfo=timezone.utc)
    monkeypatch.setattr(ocache, "datetime", Later)
    
    r2, m2 = ocache.build_result_cached(COMPANY)
    assert (m1["origin"], m2["origin"]) == ("live", "cache")
    assert r1 == r2
    assert r2["sources"][0]["retrieved_at"] == "2025-01-01"
    assert r2["sources"][1]["retrieved_at"] == "2025-01-01"
    assert m2["retrieved_at_utc"] == m1["retrieved_at_utc"]
    assert len(m2["filings"]) == 2
    assert m2["filings"][0]["source_id"] == "html:0001193125-25-083473"
    assert m2["filings"][1]["source_id"] == "html:0001104659-24-100255"


def test_refresh_refetches_and_overwrites(live):
    ocache.build_result_cached(COMPANY)
    res_new = _result()
    res_new["raw_data"][0]["value"] = 70.0
    res_new["raw_data"][1]["value"] = 70.0
    live["result"] = res_new
    
    r, m = ocache.build_result_cached(COMPANY, mode="refresh")
    assert m["origin"] == "live" and live["calls"] == 2
    assert r["raw_data"][0]["value"] == 70.0
    
    r_offline, _ = ocache.build_result_cached(COMPANY, mode="offline")
    assert r_offline["raw_data"][0]["value"] == 70.0


def test_refresh_failure_raises_and_keeps_old_entry(live):
    ocache.build_result_cached(COMPANY)
    live["fail"] = OSError("network down")
    
    with pytest.raises(OSError):
        ocache.build_result_cached(COMPANY, mode="refresh")
    
    live["fail"] = None
    r, m = ocache.build_result_cached(COMPANY, mode="offline")
    assert m["origin"] == "cache"


def test_offline_miss_raises_without_network(live):
    with pytest.raises(ocache.CacheMiss):
        ocache.build_result_cached(COMPANY, mode="offline")
    assert live["calls"] == 0


def test_corrupt_entry_auto_refetches_offline_raises(live, monkeypatch):
    _, m = ocache.build_result_cached(COMPANY)
    p = ocache.Path(m["cache_path"])
    p.write_text("{not json")
    
    _no_network(monkeypatch)
    with pytest.raises(ocache.CacheMiss, match="unusable"):
        ocache.build_result_cached(COMPANY, mode="offline")
    
    monkeypatch.undo()
    monkeypatch.setenv("OWNERSHIP_CACHE_DIR", str(p.parent))
    monkeypatch.setattr(ocache.ownership_collector, "build_result", lambda *a, **k: _result())
    
    r, m2 = ocache.build_result_cached(COMPANY)
    assert m2["origin"] == "live" and "unusable" in m2["cache_error"]
    
    r_offline, _ = ocache.build_result_cached(COMPANY, mode="offline")
    assert r_offline["sources"][0]["content_class"] == "real"


def test_synthetic_and_real_are_separate_entries(live):
    _, ms = ocache.build_result_cached(COMPANY, content_class="synthetic")
    with pytest.raises(ocache.CacheMiss):
        ocache.build_result_cached(COMPANY, mode="offline")
    
    r, mr = ocache.build_result_cached(COMPANY)
    assert mr["origin"] == "live" and r["sources"][0]["content_class"] == "real"
    
    rs, m = ocache.build_result_cached(COMPANY, content_class="synthetic", mode="offline")
    assert rs["sources"][0]["content_class"] == "synthetic"
    assert m["cache_path"] != mr["cache_path"]


@pytest.mark.parametrize("mutate", [
    lambda e: e.update(key={}),
    lambda e: e.update(result={}),
    lambda e: e.update(result=[]),
    lambda e: e.update(retrieved_at_utc=None),
    lambda e: e["result"].update(sources=[]),
    lambda e: e["result"].update(sources=[e["result"]["sources"][0]]),  # only one source
    lambda e: e["result"].update(raw_data=[e["result"]["raw_data"][0]]),  # only one data
    lambda e: e["result"]["sources"].append(e["result"]["sources"][0]),  # three sources
    lambda e: e["result"]["raw_data"][0].update(value=None, error=None),  # null without error
    lambda e: e["result"]["raw_data"][0].update(metric="other_metric"),  # wrong metric
    lambda e: e["result"]["raw_data"][0].update(unit="ratio"),  # wrong unit
    lambda e: e["result"]["sources"][0].update(source_id="CHANGED"),  # ID mismatch
    lambda e: (e["result"]["sources"][0].update(source_id="DUP"), 
               e["result"]["sources"][1].update(source_id="DUP")),  # duplicate IDs
    lambda e: e["result"]["sources"][0].update(content_class="synthetic") 
              if e["key"]["content_class"] == "real" else e["result"]["sources"][0].update(content_class="real"),  # class mismatch
    lambda e: e["result"].update(company="Wrong Corp"),  # company mismatch
    lambda e: e["result"]["sources"][0].update(accession_number=""),  # blank accession
    lambda e: e["result"]["sources"][0].update(url="ftp://sec.gov"),  # non-http
    lambda e: e["result"]["sources"][0].pop("filing_date"),  # missing filing_date
    lambda e: e["result"]["sources"][0].pop("retrieved_at"),  # missing retrieved_at
    lambda e: e["result"]["raw_data"][0].update(accession_number="different"),  # accession differs
    lambda e: e.update(retrieved_at_utc="not-a-timestamp"),  # bad UTC timestamp
    lambda e: e.update(retrieved_at_utc="2026-12-10T09:00:00+08:00"),  # non-UTC offset
    lambda e: e["result"]["raw_data"][0].update(value=float("inf")),  # inf value
    lambda e: e["result"]["raw_data"][0].update(value=float("nan")),  # nan value
    lambda e: e["result"]["sources"][0].update(url="https://:443/"),  # no hostname
])
def test_invalid_entries_rejected(live, mutate):
    _, m = ocache.build_result_cached(COMPANY)
    p = ocache.Path(m["cache_path"])
    env = json.loads(p.read_text(encoding="utf-8"))
    mutate(env)
    p.write_text(json.dumps(env), encoding="utf-8")
    
    with pytest.raises(ocache.CacheMiss):
        ocache.build_result_cached(COMPANY, mode="offline")


def test_failed_extraction_not_cached(live):
    res_fail = _result()
    res_fail["raw_data"][0].update(value=None, error="no_match: test")
    live["result"] = res_fail
    
    r, m = ocache.build_result_cached(COMPANY)
    assert r["raw_data"][0]["value"] is None
    assert m["origin"] == "live"
    
    with pytest.raises(ocache.CacheMiss):
        ocache.build_result_cached(COMPANY, mode="offline")


def test_per_filing_provenance_in_meta(live):
    r, m = ocache.build_result_cached(COMPANY)
    assert len(m["filings"]) == 2
    assert m["filings"][0]["source_id"] == "html:0001193125-25-083473"
    assert m["filings"][0]["accession"] == "0001193125-25-083473"
    assert m["filings"][0]["retrieved_at"] == "2025-01-01"
    assert m["filings"][1]["source_id"] == "html:0001104659-24-100255"
    assert m["filings"][1]["accession"] == "0001104659-24-100255"


def test_bad_mode_rejected(live):
    with pytest.raises(ValueError, match="mode must be one of"):
        ocache.build_result_cached(COMPANY, mode="invalid")
