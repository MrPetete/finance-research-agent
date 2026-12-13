"""Offline tests for the EDGAR file cache: no network, no SEC_UA."""
import copy, json
from datetime import datetime, timezone
import pytest
from src.tools import edgar_cache as ecache

ARGS = ("JD.com, Inc.", 1549802, "T", "CNY", "2024-12-31")


def _result(name, cc="real", value=1158819000000, error=None):
    return {"company": name,
            "sources": [{"source_id": "S01", "url": "https://sec.gov/f", "accession_number": "0001193125-25-083473",
                         "filing_date": "2025-04-17", "content_class": cc, "retrieved_at": "2025-01-01", "cik": "1549802"}],
            "raw_data": [{"source_id": "S01", "value": value, "unit": "CNY", "error": error,
                          "fiscal_year_end": "2024-12-31", "xbrl_tag": "T", "accession_number": "0001193125-25-083473"}]}


@pytest.fixture
def live(monkeypatch, tmp_path):
    monkeypatch.setenv("EDGAR_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("SEC_UA", raising=False)
    st = {"calls": 0, "fail": None, "result": None}

    def fake(name, cik, tag, unit, fye, metric=None, content_class="real"):
        st["calls"] += 1
        if st["fail"]:
            raise st["fail"]
        return copy.deepcopy(st["result"]) if st["result"] else _result(name, content_class)
    monkeypatch.setattr(ecache.edgar_collector, "build_result", fake)
    return st


def _no_network(monkeypatch):
    monkeypatch.setattr(ecache.edgar_collector, "build_result", lambda *a, **k: pytest.fail("network used"))


def test_replay_is_identical_and_keeps_original_timestamps(live, monkeypatch):
    r1, m1 = ecache.build_result_cached(*ARGS)
    _no_network(monkeypatch)
    class Later(datetime):  # clock advances; replay must not restamp
        @classmethod
        def now(cls, tz=None): return datetime(2030, 1, 1, tzinfo=timezone.utc)
    monkeypatch.setattr(ecache, "datetime", Later)
    r2, m2 = ecache.build_result_cached(*ARGS)
    assert (m1["origin"], m2["origin"]) == ("live", "cache")
    assert r1 == r2 and r2["sources"][0]["retrieved_at"] == "2025-01-01"
    assert r2["sources"][0]["accession_number"] == "0001193125-25-083473"
    assert (r2["raw_data"][0]["value"], r2["raw_data"][0]["unit"]) == (1158819000000, "CNY")
    assert r2["sources"][0]["content_class"] == "real"
    assert m2["retrieved_at_utc"] == m1["retrieved_at_utc"] and set(r2) == {"company", "sources", "raw_data"}


def test_refresh_refetches_and_overwrites(live):
    ecache.build_result_cached(*ARGS)
    live["result"] = _result("JD.com, Inc.", value=1)
    r, m = ecache.build_result_cached(*ARGS, mode="refresh")
    assert m["origin"] == "live" and live["calls"] == 2
    assert ecache.build_result_cached(*ARGS, mode="offline")[0]["raw_data"][0]["value"] == 1


def test_refresh_failure_raises_and_keeps_old_entry(live):
    ecache.build_result_cached(*ARGS)
    live["fail"] = OSError("network down")
    with pytest.raises(OSError):
        ecache.build_result_cached(*ARGS, mode="refresh")
    live["fail"] = None
    assert ecache.build_result_cached(*ARGS, mode="offline")[1]["origin"] == "cache"


def test_offline_miss_raises_without_network(live):
    with pytest.raises(ecache.CacheMiss):
        ecache.build_result_cached(*ARGS, mode="offline")
    assert live["calls"] == 0


def test_corrupt_entry_auto_refetches_offline_raises(live, monkeypatch):
    _, m = ecache.build_result_cached(*ARGS)
    p = ecache.Path(m["cache_path"])
    p.write_text("{not json")
    n = live["calls"]
    _no_network(monkeypatch)
    with pytest.raises(ecache.CacheMiss, match="unusable"):
        ecache.build_result_cached(*ARGS, mode="offline")
    monkeypatch.undo()  # restore fake collector for the auto repair
    monkeypatch.setenv("EDGAR_CACHE_DIR", str(p.parent))
    monkeypatch.setattr(ecache.edgar_collector, "build_result", lambda *a, **k: _result(ARGS[0]))
    r, m2 = ecache.build_result_cached(*ARGS)
    assert m2["origin"] == "live" and "unusable" in m2["cache_error"]
    assert ecache.build_result_cached(*ARGS, mode="offline")[1]["origin"] == "cache"


@pytest.mark.parametrize("mutate", [
    lambda e: e.update(key={}),                                    # wrong request
    lambda e: e.update(result={}),                                 # wrong schema
    lambda e: e.update(result=[]),                                 # not a dict
    lambda e: e.update(retrieved_at_utc=None),                     # no original timestamp
    lambda e: e["result"].update(sources=[]),                      # no source
    lambda e: e["result"].update(raw_data=[{"source_id": "S01"}]), # malformed raw_data
    lambda e: e["result"]["raw_data"][0].update(value=None),       # empty extraction
    lambda e: e["result"]["raw_data"][0].update(error="x"),        # failed extraction
    lambda e: e["result"]["sources"][0].update(content_class="synthetic"),  # class mismatch
    lambda e: e["result"].update(company="Wrong Corp"),            # company mismatch
    lambda e: e["result"]["sources"][0].update(cik="9999999"),     # CIK mismatch
    lambda e: e["result"]["raw_data"][0].update(unit="USD"),       # unit mismatch
    lambda e: e["result"]["raw_data"][0].update(fiscal_year_end="1999-12-31"),  # FY mismatch
    lambda e: e["result"]["raw_data"][0].update(xbrl_tag="OtherTag"),  # tag mismatch
    lambda e: e["result"]["raw_data"][0].update(value=float("inf")),  # inf value
    lambda e: e["result"]["sources"][0].update(source_id="S99"),   # source_id mismatch
    lambda e: e["result"]["sources"][0].update(accession_number=""),  # empty accession
    lambda e: e["result"]["sources"][0].update(url="ftp://sec.gov"),  # non-http URL
    lambda e: e["result"]["sources"][0].pop("filing_date"),        # missing filing_date
    lambda e: e["result"]["sources"][0].pop("retrieved_at"),       # missing retrieved_at
    lambda e: e["result"]["raw_data"][0].update(accession_number="0001193125-25-000002"),  # accession differs
    lambda e: e["result"]["raw_data"][0].pop("accession_number"),  # raw accession missing
    lambda e: (e["result"]["sources"][0].pop("source_id"), e["result"]["raw_data"][0].pop("source_id")),  # ids both absent
    lambda e: e["result"]["sources"][0].update(filing_date="2025-02-30"),  # impossible date
    lambda e: e["result"]["sources"][0].update(retrieved_at=""),   # blank retrieved date
    lambda e: e.update(retrieved_at_utc="not-a-timestamp"),        # bad UTC timestamp
    lambda e: e.update(retrieved_at_utc="2026-12-10T09:00:00+08:00"),  # non-UTC offset
    lambda e: e["result"]["sources"].append(dict(e["result"]["sources"][0], source_id="S02")),  # second source
    lambda e: e["result"]["raw_data"].append(dict(e["result"]["raw_data"][0])),  # second data point
    lambda e: e["result"]["raw_data"][0].update(value=True),       # boolean value
    lambda e: e["result"]["raw_data"][0].update(value=float("nan")),  # NaN value
    lambda e: e["result"]["sources"][0].update(url="http-not-a-url"),  # unparseable URL
    lambda e: e["result"]["sources"][0].update(url=123),           # URL not a string
    lambda e: e["result"]["sources"][0].update(url={"href": "https://sec.gov/"}),  # URL is an object
    lambda e: e["result"]["sources"][0].update(url="https://:443/"),  # no hostname
    lambda e: e["result"]["raw_data"][0].update(value=10**350),    # numeric overflow
])
def test_invalid_entries_rejected(live, mutate):
    _, m = ecache.build_result_cached(*ARGS)
    p = ecache.Path(m["cache_path"])
    env = json.loads(p.read_text(encoding="utf-8"))
    mutate(env)
    p.write_text(json.dumps(env), encoding="utf-8")
    with pytest.raises(ecache.CacheMiss):
        ecache.build_result_cached(*ARGS, mode="offline")


def test_synthetic_and_real_are_separate_entries(live):
    _, ms = ecache.build_result_cached(*ARGS, content_class="synthetic")
    with pytest.raises(ecache.CacheMiss):  # synthetic cache cannot satisfy a real request
        ecache.build_result_cached(*ARGS, mode="offline")
    r, mr = ecache.build_result_cached(*ARGS)
    assert mr["origin"] == "live" and r["sources"][0]["content_class"] == "real"
    rs, m = ecache.build_result_cached(*ARGS, content_class="synthetic", mode="offline")
    assert rs["sources"][0]["content_class"] == "synthetic" and m["cache_path"] != mr["cache_path"]


@pytest.mark.parametrize("res", [_result("x", error="no_xbrl_value: x", value=None),
                                 {"company": "x", "sources": [], "raw_data": []}])
def test_failed_or_empty_extraction_not_cached(live, res):
    live["result"] = res
    r, m = ecache.build_result_cached(*ARGS)
    assert r == res and m["origin"] == "live"
    with pytest.raises(ecache.CacheMiss):
        ecache.build_result_cached(*ARGS, mode="offline")


def test_bad_mode_rejected(live):
    with pytest.raises(ValueError):
        ecache.build_result_cached(*ARGS, mode="stale")


def test_auto_repairs_damaged_entry_once_then_offline_replays(live):
    _, m = ecache.build_result_cached(*ARGS)
    p = ecache.Path(m["cache_path"])
    env = json.loads(p.read_text(encoding="utf-8"))
    env["result"]["raw_data"][0]["value"] = True  # damaged evidence, request key intact
    p.write_text(json.dumps(env), encoding="utf-8")
    live["calls"] = 0
    r, m2 = ecache.build_result_cached(*ARGS)
    assert m2["origin"] == "live" and live["calls"] == 1 and "unusable" in m2["cache_error"]
    r2, m3 = ecache.build_result_cached(*ARGS, mode="offline")
    assert m3["origin"] == "cache" and r2 == r and live["calls"] == 1


def test_refresh_with_large_value_replaces_old_value_for_offline_replay(live):
    ecache.build_result_cached(*ARGS)  # caches the old value
    live["result"] = _result(ARGS[0], value=10**20)
    _, m = ecache.build_result_cached(*ARGS, mode="refresh")
    assert m["origin"] == "live"
    live["calls"] = 0
    r, m2 = ecache.build_result_cached(*ARGS, mode="offline")
    assert m2["origin"] == "cache" and r["raw_data"][0]["value"] == 10**20 and live["calls"] == 0
