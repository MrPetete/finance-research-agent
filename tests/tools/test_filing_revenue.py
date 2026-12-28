"""Review unit B. Synthetic payloads with annual report control totals.

Explicit mock transports for every refresh. This is not a captured Company Facts response.
"""
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
import json
import os
from unittest.mock import patch

from src import orchestrator
from src.agents import research_agent, report_agent
from src.tools import edgar_collector as edgar, edgar_cache as cache, filing_revenue as fr

TAG = "RevenueFromContractWithCustomerExcludingAssessedTax"
NOTICE = "Revenue comes from one issuer filing. No independent verification is available."
# Independent control data. No expected revenue appears in the implementation.
# name, cik, start, observed end, filing period, accession, filed, document, CNY
CONTROL = {
    fr.JD24: ("JD.com, Inc.", 1549802, "2024-01-01", "2024-12-31", "2025-12-31",
              "0001193125-26-157870", "2026-04-16", "d53690d20f.htm", 1_158_819_000_000),
    fr.JD25: ("JD.com, Inc.", 1549802, "2025-01-01", "2025-12-31", "2025-12-31",
              "0001193125-26-157870", "2026-04-16", "d53690d20f.htm", 1_309_085_000_000),
    fr.ALIBABA: ("Alibaba Group Holding Limited", 1577552, "2024-04-01", "2025-03-31", "2025-03-31",
                 "0000950170-25-090161", "2025-06-26", "baba-20250331.htm", 996_347_000_000),
    fr.BAIDU: ("Baidu, Inc.", 1329099, "2025-01-01", "2025-12-31", "2025-12-31",
               "0001193125-26-109289", "2026-03-17", "d38065d20f.htm", 129_079_000_000),
}


def sample(p):
    name, cik, start, end, report, acc, filed, doc, total = CONTROL[p]
    recent = dict(accessionNumber=[acc], filingDate=[filed], form=["20-F"],
                  reportDate=[report], primaryDocument=[doc])
    sub = {"name": name, "cik": f"{cik:010d}", "filings": {"recent": recent}}
    row = dict(start=start, end=end, filed=filed, accn=acc, fp="FY", fy=2025, form="20-F", val=total)
    # End date alone is insufficient. Simulate a stub duration in the same annual filing.
    rows = [dict(row, start=end[:7] + "-01", val=991), row]
    if p in (fr.JD24, fr.JD25):
        other = CONTROL[fr.JD25 if p is fr.JD24 else fr.JD24]
        rows.append(dict(row, start=other[2], end=other[3], val=other[-1]))
    facts = {"entityName": name, "cik": cik, "facts": {"us-gaap": {
        TAG: {"label": "Synthetic control concept", "units": {"CNY": rows}}}}}
    return sub, facts


@contextmanager
def intercept(p, sub, facts):
    with patch.object(edgar, "get_submissions", return_value=sub) as s, \
         patch.object(edgar, "get_companyfacts", return_value=facts) as f:
        yield
        s.assert_called_once_with(CONTROL[p][1])
        f.assert_called_once_with(CONTROL[p][1])


def validate_control(p, result):
    name, cik, start, end, report, acc, filed, doc, total = CONTROL[p]
    s, = result["sources"]
    r, = result["raw_data"]
    assert result["company"] == name == s["entity_name"] and s["cik"] == str(cik)
    assert set(result) == {"company", "sources", "raw_data"}
    assert s["source_id"] == r["source_id"] == "S01" and s["content_class"] == "synthetic"
    assert s["origin_id"] == "edgar:20f:" + acc and s["acquisition_mode"] == "edgar-api"
    assert s["document_type"] == r["form"] == "20-F" and r["metric"] == "Revenue"
    assert s["url"] == f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{doc}"
    assert s["accession_number"] == r["accession_number"] == acc
    assert s["filing_date"] == r["filed"] == filed and p.report_end == report
    assert r["fiscal_year_start"] == start and r["fiscal_year_end"] == s["reporting_period_end"] == end
    assert r["value"] == total and r["value_millions"] == total // 1_000_000
    assert r["extraction_method"] == "xbrl" and not r["error"] and not r.get("transaction_id")
    assert s["currency"] == r["unit"] == "CNY" and r["xbrl_tag"] == TAG


def rejection_matrix(p, path):
    original = path.read_bytes()
    cases = ("wrong issuer", "wrong registrant", "wrong unit", "wrong taxonomy", "wrong year",
             "stub alone", "missing start", "duplicate", "interim", "other accession",
             "wrong primary document", "wrong filing date", "wrong report period", "amendment",
             "ambiguous concept", "invalid amount", "wrong form", "duplicate filing")
    for label in cases:
        sub, facts = sample(p)
        recent = sub["filings"]["recent"]
        gaap = facts["facts"]["us-gaap"]
        units = gaap[TAG]["units"]
        rows = units["CNY"]
        item = rows[1]
        if label == "wrong issuer": facts["cik"] = 1
        elif label == "wrong registrant": sub["name"] = "Foreign registrant"
        elif label == "wrong unit": units["USD"] = units.pop("CNY")
        elif label == "wrong taxonomy": facts["facts"] = {"ifrs-full": gaap}
        elif label == "wrong year": item["end"] = "2020-12-31"
        elif label == "stub alone": rows.pop(1)
        elif label == "missing start": item.pop("start")
        elif label == "duplicate": rows.append(dict(item, val=99))
        elif label == "interim": item["fp"] = "Q4"
        elif label == "other accession": item["accn"] = "0000000000-25-111111"
        elif label == "wrong primary document": recent["primaryDocument"] = ["other.htm"]
        elif label == "wrong filing date": item["filed"] = "2023-12-28"
        elif label == "wrong report period": recent["reportDate"] = ["2023-12-31"]
        elif label == "amendment": rows.append(dict(item, form="20-F/A"))
        elif label == "ambiguous concept": gaap["Revenues"] = deepcopy(gaap[TAG])
        elif label == "invalid amount": item["val"] = True
        elif label == "wrong form": item["form"] = "10-K"
        elif label == "duplicate filing": recent["accessionNumber"] *= 2
        with intercept(p, sub, facts):
            try:
                fr.collect(p, mode="refresh", content_class="synthetic")
            except fr.EvidenceError:
                pass
            else:
                raise AssertionError("accepted " + label)
        assert path.read_bytes() == original, "bad refresh displaced a valid entry"
    # Mutate only throwaway fixture files. Recompute digest in semantic cases.
    corruptions = ("url", "start", "transaction", "retrieval", "checksum")
    for label in corruptions:
        env = json.loads(original)
        if label == "url": env["result"]["sources"][0]["url"] = "https://example.invalid/"
        if label == "start": env["result"]["raw_data"][0]["fiscal_year_start"] = "2001-01-01"
        if label == "transaction": env["result"]["raw_data"][0]["transaction_id"] = "other"
        if label == "retrieval": env["retrieved_at_utc"] = "2026-01-01"
        if label == "checksum":
            env["result"]["raw_data"][0]["value"] *= 1000
        else:
            env.pop("digest")
            env["digest"] = fr._digest(env)
        path.write_text(json.dumps(env), encoding="utf-8")
        try:
            fr.collect(p, mode="offline", content_class="synthetic")
        except cache.CacheMiss:
            pass
        else:
            raise AssertionError("accepted cache mutation " + label)
        finally:
            path.write_bytes(original)
    return {"invalid_refreshes_rejected": len(cases), "corrupt_replays_rejected": len(corruptions)}


def check_jd(root):
    results = {}
    with patch.dict(os.environ, {"EDGAR_CACHE_DIR": str(root)}):
        os.environ.pop("SEC_UA", None)
        for p in (fr.JD24, fr.JD25):
            sub, data = sample(p)
            with intercept(p, sub, data):
                result, meta = fr.collect(p, mode="refresh", content_class="synthetic")
            validate_control(p, result)
            replay, m = fr.collect(p, mode="offline", content_class="synthetic")
            assert result == replay and m["retrieved_at_utc"] == meta["retrieved_at_utc"]
            assert m["origin"] == "cache" and meta["origin"] == "live"
            results[p.end] = rejection_matrix(p, Path(meta["cache_path"]))
        assert len(list(root.glob("*.json"))) == 2
    return {"adversarial_input": "same end, FY and filed date, wrong duration first",
            "review_policy": "requires exact start and end", "checks": results}


def preview(state):
    """Illustrate the one decision for Pete. No replacement of the shared generator."""
    text = report_agent.generate_report(state)
    warning = "⚠️ Evidence unavailable."
    assert text.count(warning) == 1 and state["evidence"]["coverage"] == {
        "revenue_available": True, "ownership_usable": 0}
    assert len(state["raw_data"]) == 1 and state["company"] in (fr.ALIBABA.name, fr.BAIDU.name)
    return text.replace(warning, NOTICE)


def check_companies(root):
    reports = []
    with patch.dict(os.environ, {"EDGAR_CACHE_DIR": str(root)}), \
         patch.object(research_agent, "build_ownership_result_cached",
                      side_effect=AssertionError("JD ownership")) as ownership, \
         patch.object(research_agent, "build_result_cached", side_effect=AssertionError("JD data")) as jd:
        os.environ.pop("SEC_UA", None)
        for p, alias, ticker in ((fr.ALIBABA, "Alibaba", "BABA"), (fr.BAIDU, "Baidu", "BIDU")):
            blank, miss = fr.revenue_only(alias, mode="offline", content_class="synthetic")
            assert not blank["sources"] and not miss["by_source"] and miss["origin"] is None
            with intercept(p, *sample(p)):
                result, meta = fr.revenue_only(alias, ticker, "refresh", content_class="synthetic")
            validate_control(p, result)
            assert meta["origin"] == "live" and meta["mode"] == "refresh"
            assert meta["by_source"] == {"S01": dict(origin="live", retrieved_at_utc=meta["retrieved_at_utc"])}
            with patch.object(edgar, "get_submissions", side_effect=AssertionError("offline lookup")), \
                 patch.object(edgar, "get_companyfacts", side_effect=AssertionError("offline lookup")), \
                 patch.object(orchestrator, "run_research_with_meta",
                              side_effect=lambda name: fr.revenue_only(name, mode="offline", content_class="synthetic")):
                state = orchestrator.analyze_company(ticker.lower())
                assert {k: state[k] for k in result} == result
                evidence = state["evidence"]
                stamp = meta["retrieved_at_utc"]
                assert evidence == {"origin": "cache", "mode": "offline", "retrieved_at_utc": stamp,
                                    "by_source": {"S01": {"origin": "cache", "retrieved_at_utc": stamp}},
                                    "coverage": {"revenue_available": True, "ownership_usable": 0}}
                assert not state["verified_facts"] and not state["contradictions"]
                assert fr.revenue_only(p.name, mode="auto", content_class="synthetic")[0] == result
                assert not fr.revenue_only(alias, mode="offline")[0]["sources"]  # real namespace is empty
                md = preview(state)
                assert f"CNY {CONTROL[p][-1]:,}" in md and f"fiscal year ended {p.end}" in md
                assert f"filed {p.filed}]({p.url})" in md and "cached" in md and stamp in md
                assert NOTICE in md and "(synthetic)" in md and "risk" not in md.lower()
                assert all(x not in md for x in ("JD.com", "Dada", "Evidence unavailable", "## Verified facts"))
            path = cache._path(fr._key(p, "synthetic"))
            reports.append(dict(ticker=ticker, report_preview=md, accession=p.accession, end=p.end,
                                status="fixture only, live concept unconfirmed", **rejection_matrix(p, path)))
        for other in ("JD", "Dada", "", "Baidu Group unrelated", "Alibaba Pictures"):
            assert fr.revenue_only(other)[1] is None
        assert fr.revenue_only("Alibaba", "BIDU")[1] is None
        assert len(list(root.glob("*.json"))) == 2
        ownership.assert_not_called()
        jd.assert_not_called()
    return reports


def test_pinned_jd_duration_and_replay(tmp_path):
    check_jd(tmp_path)


def test_two_issuer_preview_and_replay(tmp_path):
    check_companies(tmp_path)
