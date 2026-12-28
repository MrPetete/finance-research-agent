"""Offline regression for BABA 0001577552, including comparative years and USD."""
from copy import deepcopy
from unittest.mock import patch

import pytest

from src.tools import filing_revenue as fr
from src.tools.directory_research import identify, replay
from tests.tools.test_company_directory import load, row
from tests.tools.test_filing_revenue import sample, intercept, TAG

SHORT = "Alibaba Group Holding Ltd"
LONG = "Alibaba Group Holding Limited"
P = fr.ALIBABA


def inputs():
    sub, facts = sample(P)
    sub["name"] = facts["entityName"] = SHORT
    section = facts["facts"]["us-gaap"]
    units = section.pop(TAG)["units"]
    section["Revenues"] = dict(units=units)
    annual = units["CNY"][-1]
    units["CNY"].insert(0, dict(annual, accn="0001193125-26-231755", filed="2026-06-01", fy=2026))
    units["USD"] = [dict(annual, val=100)]
    return sub, facts


def test_recorded_spelling_and_comparatives(tmp_path, monkeypatch):
    monkeypatch.setenv("EDGAR_CACHE_DIR", str(tmp_path / "rev"))
    monkeypatch.delenv("SEC_UA", raising=False)
    d = load(tmp_path, {"0": row("BABA", P.cik, SHORT)})
    sub, facts = inputs()
    original = deepcopy((sub, facts))
    with intercept(P, sub, facts):
        fresh, meta = fr.collect(P, mode="refresh", content_class="synthetic")
    assert original == (sub, facts)
    source, = fresh["sources"]
    point, = fresh["raw_data"]
    assert fresh["company"] == LONG and source["cik"] == "1577552"
    assert source["accession_number"] == point["accession_number"] == "0000950170-25-090161"
    assert source["url"] == P.url and source["filing_date"] == "2025-06-26"
    assert point["xbrl_tag"] == "Revenues" and point["value"] == 996_347_000_000
    assert point["unit"] == "CNY" and point["fiscal_year_start"] == "2024-04-01"
    assert point["fiscal_year_end"] == "2025-03-31"
    with patch.object(fr.edgar, "get_submissions", side_effect=AssertionError), \
            patch.object(fr.edgar, "get_companyfacts", side_effect=AssertionError):
        for q in ["BABA", "Alibaba", SHORT, LONG]:
            decision, (result, cached) = replay(d, q, allow_candidates=True, content_class="synthetic")
            assert decision.status == "candidate_only" and result == fresh
            assert cached["origin"] == "cache" and cached["retrieved_at_utc"] == meta["retrieved_at_utc"]
            if q == SHORT:
                for hint in (None, "BABAF", "BBAAY", "Alibaba"):
                    assert fr.revenue_only(q, hint, mode="offline", content_class="synthetic")[1] is None
                assert fr.revenue_only(q, "BABA", mode="offline", content_class="synthetic")[0] == fresh
            else:
                assert fr.revenue_only(q, mode="offline", content_class="synthetic")[0] == fresh


@pytest.mark.parametrize("case", ["sub_name", "facts_name", "sub_cik", "facts_cik", "only_later",
                                   "usd_only", "duplicate", "wrong_start", "wrong_filed", "wrong_doc"])
def test_unrelated_or_unbound(case):
    sub, facts = inputs()
    units = facts["facts"]["us-gaap"]["Revenues"]["units"]
    rows = units["CNY"]
    if case == "sub_name":
        sub["name"] = "Alibaba Group Holding Ltd Services"
    elif case == "facts_name":
        facts["entityName"] = "Alibaba Group Holdings Ltd"
    elif case == "sub_cik":
        sub["cik"] = str(fr.BAIDU.cik)
    elif case == "facts_cik":
        facts["cik"] = fr.BAIDU.cik
    elif case == "only_later":
        rows.pop()
    elif case == "usd_only":
        del units["CNY"]
    elif case == "duplicate":
        rows.append(dict(rows[-1]))
    elif case == "wrong_start":
        rows[-1]["start"] = "2024-04-02"
    elif case == "wrong_filed":
        rows[-1]["filed"] = "2025-06-27"
    else:
        sub["filings"]["recent"]["primaryDocument"][0] = "wrong.htm"
    with pytest.raises(fr.EvidenceError):
        fr._match(P, sub, facts)


@pytest.mark.parametrize("cik,title", [(42, SHORT), (P.cik, "Alibaba Group Holdings Ltd"),
                                       (P.cik, "Alibaba Group Holding Ltd ADR"), (P.cik, "Alibaba")])
def test_wrong_ticker_mapping(tmp_path, cik, title):
    d = load(tmp_path, {"0": row("BABA", cik, title)})
    assert identify(d, "BABA").status == "identity_conflict"
    assert replay(d, "BABA", allow_candidates=True)[1] is None


def test_alias_has_no_power_over_conflicting_listings(tmp_path):
    d = load(tmp_path, {"0": row("BABA", P.cik, SHORT), "1": row("OTHER", 42, LONG)})
    assert identify(d, LONG).status == "ambiguous"
    assert identify(d, "BABA", "OTHER").status == "identity_conflict"
    assert identify(d, "Alibaba Group").status == "unknown"
    assert replay(d, SHORT)[1] is None
