"""Review unit A. Works on unmodified dev. No SEC, model, user cache or app server."""
import os
from copy import deepcopy
from datetime import datetime, timezone
from unittest.mock import patch

from src.tools import edgar_cache as cache, edgar_collector as ec
from src.agents.verification_agent import run_verification
from src.agents.report_agent import generate_report

NAME = "JD.com, Inc."
TAG = "RevenueFromContractWithCustomerExcludingAssessedTax"
ACC = "0001193125-26-157870"
DOC = "d53690d20f.htm"
URL = "https://www.sec.gov/Archives/edgar/data/1549802/000119312526157870/d53690d20f.htm"
FILED = "2026-04-16"
VALUES = {2024: 1_158_819_000_000, 2025: 1_309_085_000_000}
STAMP = {y: f"2026-12-{y-2000:02}T11:30:00+00:00" for y in VALUES}
EMPTY = {"contradictions": [], "verified_facts": []}


def payloads():
    recent = dict(form=["20-F", "20-F"], filingDate=[FILED, "2025-04-17"],
                  reportDate=["2025-12-31", "2024-12-31"],
                  accessionNumber=[ACC, "0001193125-25-083473"],
                  primaryDocument=[DOC, "d871796d20f.htm"])
    # Both current rows have fiscal filing label 2025. The start and end distinguish claims.
    rows = [dict(start=f"{y}-01-01", end=f"{y}-12-31", fy=2025, fp="FY", form="20-F",
                 val=VALUES[y], filed=FILED, accn=ACC) for y in (2025, 2024)]
    rows.insert(0, dict(rows[1], fy=2024, filed="2025-04-17", accn="0001193125-25-083473"))
    return (dict(cik="0001549802", name=NAME, filings={"recent": recent}),
            dict(cik=1549802, entityName=NAME, facts={"us-gaap": {TAG: {"units": {"CNY": rows}}}}))


def request(year, mode):
    return cache.build_result_cached(NAME, 1549802, TAG, "CNY", f"{year}-12-31",
                                     metric="Revenue", content_class="synthetic", mode=mode)


def verify_row(pair, year, origin):
    result, meta = pair
    assert set(result) == {"company", "sources", "raw_data"} and result["company"] == NAME
    s, = result["sources"]
    r, = result["raw_data"]
    assert s["source_id"] == r["source_id"] == "S01"
    assert s["cik"] == "1549802" and s["entity_name"] == NAME and s["url"] == URL
    assert s["content_class"] == "synthetic" and s["origin_id"] == "edgar:20f:" + ACC
    assert s["filing_date"] == r["filed"] == FILED and s["document_type"] == r["form"] == "20-F"
    assert s["accession_number"] == r["accession_number"] == ACC
    assert s["reporting_period_end"] == r["fiscal_year_end"] == f"{year}-12-31"
    assert r["fiscal_year_start"] == f"{year}-01-01" and r["extraction_method"] == "xbrl"
    assert r["metric"] == "Revenue" and r["xbrl_tag"] == TAG and not r.get("transaction_id")
    assert r["value"] == VALUES[year] and r["unit"] == s["currency"] == "CNY" and not r["error"]
    assert meta["origin"] == origin and meta["retrieved_at_utc"] == STAMP[year]
    assert meta["cache_error"] is None and run_verification(result) == EMPTY
    provenance = dict(origin=origin, retrieved_at_utc=STAMP[year])
    evidence = dict(provenance, mode=meta["mode"], by_source={"S01": provenance},
                    coverage={"revenue_available": True, "ownership_usable": 0})
    text = generate_report(dict(result, evidence=evidence))
    block = (f"- **Revenue: CNY {VALUES[year]:,}** (fiscal year {year}-01-01 to {year}-12-31) (synthetic)  \n"
             f"  [S01 · U.S. Securities and Exchange Commission / EDGAR · 20-F · filed {FILED}]({URL})")
    assert text.count(block) == 1 and text.count(URL) == 1 and STAMP[year] in text
    assert ("**Evidence:** cached" if origin == "cache" else "**Evidence:** live") in text
    assert "risk" not in text.lower() and "## Verified facts" not in text


def exercise(root):
    from pathlib import Path
    sub, facts = payloads()
    fresh, replay = {}, {}
    with patch.dict(os.environ, {"EDGAR_CACHE_DIR": str(root)}):
        os.environ.pop("SEC_UA", None)
        with patch.object(ec, "get_submissions", return_value=sub) as subs, \
             patch.object(ec, "get_companyfacts", return_value=facts) as inputs:
            for y in VALUES:
                with patch.object(cache, "datetime", wraps=datetime) as clock:
                    clock.now.return_value = datetime.fromisoformat(STAMP[y])
                    fresh[y] = request(y, "refresh")
                    clock.now.assert_called_once_with(timezone.utc)
                verify_row(fresh[y], y, "live")
            assert subs.call_count == inputs.call_count == 2
            assert all(c.args == (1549802,) for c in subs.call_args_list + inputs.call_args_list)
        paths = {y: Path(pair[1]["cache_path"]) for y, pair in fresh.items()}
        assert len(set(paths.values())) == 2 and all(p.parent == root for p in paths.values())
        with patch.object(ec, "build_result", side_effect=AssertionError("offline fetch")) as blocked:
            for y in (2025, 2024):
                replay[y] = request(y, "offline")
                verify_row(replay[y], y, "cache")
                assert replay[y][0] == fresh[y][0] and replay[y][1]["cache_path"] == str(paths[y])
            paths[2024].write_bytes(paths[2025].read_bytes())  # throwaway fixture only
            try:
                request(2024, "offline")
            except cache.CacheMiss:
                pass
            else:
                raise AssertionError("FY2025 cache accepted for FY2024")
            assert request(2025, "offline") == replay[2025]
            blocked.assert_not_called()
    # Verify both years together. One original filing has one citation identity.
    combo = deepcopy(replay[2024][0])
    combo["raw_data"].append(deepcopy(replay[2025][0]["raw_data"][0]))
    assert run_verification(combo) == EMPTY
    rendered = generate_report(combo)
    for y in VALUES:
        block, = (b for b in rendered.split("\n\n") if f"**Revenue: CNY {VALUES[y]:,}**" in b)
        assert f"fiscal year {y}-01-01 to {y}-12-31" in block and block.rstrip("\n").endswith(f"]({URL})")
    # Distinct origins prevent the same-origin guard masking a fiscal-period bug.
    combo["sources"].append(dict(source_id="S02", origin_id="synthetic:other", content_class="synthetic"))
    other = combo["raw_data"][1]
    other["source_id"] = "S02"
    assert 1 - VALUES[2024] / VALUES[2025] > 0.10
    assert run_verification(combo) == EMPTY
    other.update(fiscal_year_start="2024-01-01", fiscal_year_end="2024-12-31")
    control = run_verification(combo)
    assert not control["verified_facts"] and len(control["contradictions"]) == 1
    assert control["contradictions"][0]["period"] == "2024-12-31"
    return {"transport": "mocked SEC JSON", "refresh_and_offline": list(VALUES),
            "fiscal_year_end_to_cny": {f"{y}-12-31": v for y, v in VALUES.items()},
            "accession": ACC, "url": URL, "original_utc_preserved": True,
            "swapped_cache_rejected": True, "different_period_conflicts": 0,
            "different_period_agreements": 0, "same_period_control_conflicts": 1}


def test_jd_two_fiscal_years_one_filing(tmp_path):
    exercise(tmp_path)
