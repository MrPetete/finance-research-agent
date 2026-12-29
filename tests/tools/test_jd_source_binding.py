"""JD issuer identity, filing consistency and cache preservation using synthetic data."""
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from src.tools import edgar_cache as cache, edgar_collector as ec
from tests.tools.test_jd_fiscal_periods import ACC, DOC, TAG, URL, payloads, request
from tests.tools.test_jd_period_guard import refresh


@pytest.fixture
def seed(tmp_path, monkeypatch):
    monkeypatch.setenv("EDGAR_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("SEC_UA", raising=False)
    good, meta = refresh(*payloads())
    assert good["sources"][0]["url"] == URL
    return Path(meta["cache_path"]), good, meta["retrieved_at_utc"]


@pytest.mark.parametrize("case", [
    "facts_cik", "sub_cik", "missing_facts_cik", "missing_sub_cik", "sub_name", "facts_name",
    "duplicate_accession", "missing_doc", "bad_accession", "bad_date", "early_date",
    "no_value", "bool_value", "infinite_value", "missing_value", "wrong_filing_period",
])
def test_mixed_or_invalid_refresh_cannot_replace_good_jd(seed, case):
    path, good, stamp = seed
    before = path.read_bytes()
    sub, facts = payloads()
    recent = sub["filings"]["recent"]
    rows = facts["facts"]["us-gaap"][TAG]["units"]["CNY"]
    row = rows[-1]
    rows[:] = [row]
    row["val"] = 42
    if case == "facts_cik":
        facts["cik"] = 1577552
    elif case == "sub_cik":
        sub["cik"] = "0001577552"
    elif case == "missing_facts_cik":
        del facts["cik"]
    elif case == "missing_sub_cik":
        del sub["cik"]
    elif case == "sub_name":
        sub["name"] = "Alibaba Group Holding Limited"
    elif case == "facts_name":
        facts["entityName"] = "Alibaba Group Holding Limited"
    elif case == "duplicate_accession":
        recent["accessionNumber"][1] = ACC
    elif case == "missing_doc":
        recent["primaryDocument"] = []
    elif case == "bad_accession":
        row["accn"] = "invalid"
    elif case == "bad_date":
        row["filed"] = recent["filingDate"][0] = "2026-02-30"
    elif case == "early_date":
        row["filed"] = recent["filingDate"][0] = "2023-09-01"
    elif case == "no_value":
        row["val"] = None
    elif case == "bool_value":
        row["val"] = True
    elif case == "infinite_value":
        row["val"] = float("inf")
    elif case == "missing_value":
        del row["val"]
    elif case == "wrong_filing_period":
        recent["reportDate"][0] = "2023-12-31"
    rejected, _ = refresh(sub, facts)
    point, = rejected["raw_data"]
    assert point["value"] is None and point["error"]
    assert path.read_bytes() == before
    replay, meta = request(2024, "offline")
    assert replay == good and meta["retrieved_at_utc"] == stamp


@pytest.mark.parametrize("case", ["entity", "other_doc", "early_date", "value"])
def test_jd_changed_cache_rejected(seed, case):
    path, _, _ = seed
    envelope = json.loads(path.read_text(encoding="utf-8"))
    source, = envelope["result"]["sources"]
    point, = envelope["result"]["raw_data"]
    if case == "entity":
        source["entity_name"] = "Alibaba Group Holding Limited"
    elif case == "other_doc":
        source["url"] = URL.replace(DOC, "unrelated.htm")
    elif case == "early_date":
        source["filing_date"] = point["filed"] = "2023-12-31"
    elif case == "value":
        point["value"] = 42
    path.write_text(json.dumps(envelope), encoding="utf-8")
    with patch.object(ec, "build_result", side_effect=AssertionError("offline fetch")):
        with pytest.raises(cache.CacheMiss):
            request(2024, "offline")


def test_jd_older_filing_uses_its_own_index(seed):
    sub, facts = payloads()
    sub["name"] = "JD.COM, INC."
    sub["cik"], facts["cik"] = 1549802, "0001549802"
    for column in sub["filings"]["recent"].values():
        column.pop(0)
    result, _ = refresh(sub, facts)
    assert result["sources"][0]["url"] == URL.replace(DOC, ACC + "-index.htm")
    assert request(2024, "offline")[0] == result
