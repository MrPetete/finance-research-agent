"""Run with the optional data patch and test_jd_fiscal_periods.py only."""
import json
from unittest.mock import patch
import pytest
from src.tools import edgar_cache as cache, edgar_collector as ec
from tests.tools.test_jd_fiscal_periods import payloads, request, TAG, VALUES, URL


def refresh(sub, facts):
    with patch.object(ec, "get_submissions", return_value=sub), \
         patch.object(ec, "get_companyfacts", return_value=facts):
        return request(2024, "refresh")


@pytest.mark.parametrize("first", [True, False])
def test_jd_exact_annual_duration(tmp_path, monkeypatch, first):
    monkeypatch.setenv("EDGAR_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("SEC_UA", raising=False)
    sub, facts = payloads()
    rows = facts["facts"]["us-gaap"][TAG]["units"]["CNY"]
    short = dict(rows[-1], start="2024-10-01", val=1)
    rows.insert(0 if first else len(rows), short)
    result, meta = refresh(sub, facts)
    assert result["raw_data"][0]["value"] == VALUES[2024]
    assert result["sources"][0]["url"] == URL
    assert request(2024, "offline")[0] == result


@pytest.mark.parametrize("bad", ["stub", "missing", "conflict", "filed", "document"])
def test_unusable_refresh_preserves_valid_cache(tmp_path, monkeypatch, bad):
    monkeypatch.setenv("EDGAR_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("SEC_UA", raising=False)
    sub, facts = payloads()
    good, _ = refresh(sub, facts)
    rows = facts["facts"]["us-gaap"][TAG]["units"]["CNY"]
    rows[:] = [rows[-1]]
    if bad == "stub": rows[0]["start"] = "2024-10-01"
    if bad == "missing": rows[0].pop("start")
    if bad == "conflict": rows.append(dict(rows[0], val=1))
    if bad == "filed": sub["filings"]["recent"]["filingDate"][0] = "2026-04-17"
    if bad == "document": sub["filings"]["recent"]["primaryDocument"][0] = "../wrong.htm"
    failed, _ = refresh(sub, facts)
    assert failed["raw_data"][0]["value"] is None and failed["raw_data"][0]["error"]
    assert request(2024, "offline")[0] == good


@pytest.mark.parametrize("mutation", ["start", "filed", "source_end", "accession_path", "transaction", "origin"])
def test_wrong_replay_is_a_miss(tmp_path, monkeypatch, mutation):
    monkeypatch.setenv("EDGAR_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("SEC_UA", raising=False)
    refresh(*payloads())
    path, = tmp_path.glob("*.json")
    env = json.loads(path.read_text(encoding="utf-8"))
    source, = env["result"]["sources"]
    point, = env["result"]["raw_data"]
    if mutation == "start": point["fiscal_year_start"] = "2024-10-01"
    if mutation == "filed": point["filed"] = "2020-01-01"
    if mutation == "source_end": source["reporting_period_end"] = "2025-12-31"
    if mutation == "accession_path": source["url"] = URL.replace("26157870", "25157870")
    if mutation == "transaction": point["transaction_id"] = "inappropriate"
    if mutation == "origin": source["origin_id"] = "unrelated"
    path.write_text(json.dumps(env), encoding="utf-8")
    with patch.object(ec, "build_result", side_effect=AssertionError("offline attempted refresh")):
        with pytest.raises(cache.CacheMiss):
            request(2024, "offline")
