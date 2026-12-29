"""Offline review adapter for validated annual revenue. Never registered with the app.

The coordinator must first verify the original seal, Git pins and replay. This
module cross-checks evidence, but does not authenticate a caller's summary.
Use isolated EDGAR_CACHE_DIR and, optionally, OWNERSHIP_CACHE_DIR only.

Legacy JD entries with matching UTC dates need no migration. If a local date
disagrees with the UTC capture, keep the original intact. Rebuild both periods
in a separate cache from the same reviewed responses and original UTC time.
If unavailable, refresh and revalidate the snapshot and summary together.
Never edit a timestamp or bypass the citation checks to make replay succeed.
"""
from copy import deepcopy

from src.tools import edgar_cache as cache, filing_revenue as fr, ownership_cache
from src.tools.directory_research import identify
from src.tools.sec_ua import check_content_class

# Keep S01 for the legacy JD period, even if only S02 is present.
PROFILES = {"JD": (("S01", fr.JD24), ("S02", fr.JD25)),
            "BABA": (("S03", fr.ALIBABA),), "BIDU": (("S04", fr.BAIDU),)}


def _reviewed(summary, directory, ticker, kind):
    """Read the validation section of an already replayed, matching summary."""
    if not summary:
        return {}
    v = summary["validation"]
    if (summary["status"] != "PASS" or summary["current"] is not True
            or summary["offline_repeat_identical"] is not True or summary["sec_requests"] != 7
            or summary["failure"] is not None or summary["retry_count"] != 0
            or summary["refs_before"] != summary["refs_after"]
            or v["status"] != "PASS" or v["content_class"] != kind
            or v["directory"]["status"] != "PASS" or v["directory"]["sha256"] != directory.sha256):
        return {}
    item = v["companies"][ticker]
    lookup = v["lookups"][ticker]
    expected = [p.end for _, p in PROFILES[ticker]]
    if (item["issues"] or item["report_citations"] != "PASS" or item["false_comparisons"] != 0
            or lookup["status"] != "matched" or lookup["ticker"] != ticker
            or lookup["cik"] != directory.resolve_ticker(ticker).cik
            or lookup["revenue_period_ends"] != expected
            or [o["end"] for o in item["observations"]] != expected):
        return {}
    return {o["end"]: o for o in item["observations"]}


def _row(sid, p, control, kind):
    if p.cik == fr.JD24.cik:
        data, meta = cache.build_result_cached(p.name, p.cik, fr.CONCEPTS[0], "CNY", p.end,
                                               metric="Revenue", mode="offline", content_class=kind)
    else:
        data, meta = fr.collect(p, mode="offline", content_class=kind)
    s, = deepcopy(data["sources"])
    r, = deepcopy(data["raw_data"])
    stamp = meta["retrieved_at_utc"]
    expected = dict(start=p.start, end=p.end, filing_period_end=p.report_end,
                    cik=str(p.cik).zfill(10), form="20-F", accession=p.accession,
                    filing_date=p.filed, url=p.url, currency="CNY", amount=r["value"],
                    taxonomy="us-gaap", concept=r["xbrl_tag"], facts_retrieved_at_utc=stamp,
                    replay="PASS")
    if not (all(control.get(k) == v for k, v in expected.items())
            and meta["origin"] == "cache" and not meta.get("cache_error")
            and data["company"] == p.name and s["cik"] == str(p.cik) and s["content_class"] == kind
            and s["url"] == p.url and s["origin_id"] == "edgar:20f:" + p.accession
            and s["accession_number"] == r["accession_number"] == p.accession
            and s["filing_date"] == r["filed"] == p.filed and s["retrieved_at"] == stamp[:10]
            and s["source_id"] == r["source_id"] == "S01" and s["currency"] == r["unit"] == "CNY"
            and r["metric"] == "Revenue" and r["fiscal_year_start"] == p.start
            and r["fiscal_year_end"] == s["reporting_period_end"] == p.end):
        raise ValueError("Replay does not match reviewed evidence")
    s["source_id"] = r["source_id"] = sid
    s["reporting_period_end"] = p.report_end  # Filing date range only in the combined view.
    return s, r, dict(origin="cache", retrieved_at_utc=stamp)


def preview(directory, company, ticker=None, *, summary=None, content_class="real",
            include_ownership=False):
    """Return a test envelope. Existing research functions and cache formats stay unchanged."""
    check_content_class(content_class)
    plan = identify(directory, company, ticker)
    issuers = plan.identity.listings
    ok = plan.status in ("directory_only", "jd_offline", "candidate_only")
    symbols = {i.ticker for i in issuers}
    symbol = next(iter(symbols)) if ok and len(symbols) == 1 else None
    name = issuers[0].name if ok else None
    lookup = dict(status="matched" if ok else plan.status, ticker=symbol, name=name,
                  cik=plan.identity.cik if ok else None, revenue_period_ends=[],
                  ownership_comparison_supported=plan.ticker == "JD", analysis_supported=False)
    result = dict(company=name or company, sources=[], raw_data=[])
    view = dict(lookup=lookup, result=result, meta=None)
    if ok:
        lookup["analysis_status"] = "pending_validation" if plan.ticker in PROFILES else "unsupported"
    if plan.ticker not in PROFILES:
        return view
    controls = _reviewed(summary, directory, plan.ticker, content_class)
    if not controls:
        return view
    result["company"] = PROFILES[plan.ticker][0][1].name
    by_source = {}
    for sid, profile in PROFILES[plan.ticker]:
        try:
            source, row, info = _row(sid, profile, controls[profile.end], content_class)
        except cache.CacheMiss:
            continue
        if by_source and info != next(iter(by_source.values())):
            raise ValueError("JD periods must come from the same snapshot")
        result["sources"].append(source)
        result["raw_data"].append(row)
        by_source[sid] = info
        lookup["revenue_period_ends"].append(profile.end)
    if plan.ticker == "JD" and include_ownership is True:
        from src.agents.research_agent import _merge
        try:
            pair = ownership_cache.build_result_cached(content_class=content_class, mode="offline")
        except ownership_cache.CacheMiss:
            pass
        else:
            _merge(result, by_source, pair, ownership=True)
    origins = {s["origin_id"] for s in result["sources"]
               if s["source_id"] in by_source and s["source_id"].startswith("html:")}
    stamps = {m["retrieved_at_utc"] for m in by_source.values()}
    coverage = dict(revenue_available=bool(lookup["revenue_period_ends"]), ownership_usable=len(origins))
    lookup["analysis_supported"] = bool(by_source)
    if by_source:
        lookup["analysis_status"] = "available"
    view["meta"] = dict(mode="offline", origin="cache" if by_source else None, by_source=by_source,
                        retrieved_at_utc=next(iter(stamps)) if len(stamps) == 1 else None, coverage=coverage)
    return view
