"""Combine JD revenue and ownership evidence, keeping provenance separate."""
import math
import os
from datetime import date, datetime, timedelta
from http.client import HTTPException
from gzip import BadGzipFile
from ssl import SSLError
from urllib.error import URLError

import src.config  # noqa: F401  preserve existing app configuration
from src.tools.edgar_cache import MODES, CacheMiss as RevenueCacheMiss, build_result_cached
from src.tools.ownership_cache import (
    CacheMiss as OwnershipCacheMiss,
    build_result_cached as build_ownership_result_cached,
)
from src.tools.sec_ua import SecUserAgentError


JD_ALIASES = {"jd", "jd.com", "jd.com, inc."}
JD_NAME = "JD.com, Inc."
FISCAL_YEAR_END = "2024-12-31"
OWNERSHIP_IDS = ("html:0001193125-25-083473", "html:0001104659-24-100255")
# Limit recovery to expected acquisition errors at each cached API boundary.
OUTAGES = (SecUserAgentError, URLError, TimeoutError, ConnectionError, HTTPException,
           SSLError, BadGzipFile, EOFError)


def _by_id(rows, allowed):
    index = {}
    for row in rows:
        sid = row.get("source_id")
        if sid not in allowed or sid in index:
            raise ValueError(f"Unexpected or duplicate source_id: {sid}")
        index[sid] = row
    return index


def _usable(source, raw, ownership):
    """Retain explicit extraction errors. Malformed successes must not reach verification."""
    value = raw.get("value")
    if raw.get("error"):
        if value is not None or raw.get("transaction_id") is not None:
            raise ValueError("Failed observation claims a value or transaction")
        return False
    if type(value) not in (int, float) or (isinstance(value, float) and not math.isfinite(value)):
        raise ValueError("Invalid observation value")
    if source.get("content_class") not in ("real", "synthetic") or not source.get("url"):
        raise ValueError("Missing source classification or URL")
    if not ownership:
        if (raw.get("metric") != "Revenue" or raw.get("unit") != "CNY"
                or raw.get("fiscal_year_end") != FISCAL_YEAR_END
                or raw.get("transaction_id") is not None):
            raise ValueError("Unexpected revenue record")
        return True

    event = raw.get("event_date")
    if (raw.get("metric") != "jd_ownership_pct_of_dada" or raw.get("unit") != "percent"
            or not 0 <= value <= 100 or raw.get("fiscal_year_end") is not None
            or raw.get("transaction_id") != "walmart_dada_2024_09"
            or not isinstance(event, str) or event != source.get("event_date")
            or not isinstance(raw.get("excerpt"), str) or not raw["excerpt"].strip()
            or not isinstance(source.get("origin_id"), str) or not source["origin_id"].strip()):
        raise ValueError("Invalid ownership evidence")
    if event != "2024-09" and not (len(event) == 10 and event.startswith("2024-09-")
                                  and date.fromisoformat(event).isoformat() == event):
        raise ValueError("Invalid ownership date")
    return True


def _merge(result, by_source, batch, *, ownership):
    """Join only within the supplying collector, in the agreed display order."""
    data, meta = batch
    if data["company"] != JD_NAME:
        raise ValueError("Collector returned another company")
    order = OWNERSHIP_IDS if ownership else ("S01",)
    sources = _by_id(data["sources"], order)
    points = _by_id(data["raw_data"], order)
    if sources.keys() != points.keys():
        raise ValueError("Unpaired source and observation")
    for sid in order:
        if sid not in sources:
            continue
        source, raw = sources[sid], points[sid]
        if (source.get("accession_number") != raw.get("accession_number")
                or (ownership and sid != "html:" + str(source.get("accession_number")))):
            raise ValueError("Mismatched accession")
        result["sources"].append(source)
        result["raw_data"].append(raw)
        if _usable(source, raw, ownership):
            origin = meta.get("origin")
            stamp = meta.get("retrieved_at_utc")
            if (origin not in ("cache", "live") or not isinstance(stamp, str)
                    or datetime.fromisoformat(stamp).utcoffset() != timedelta(0)):
                raise ValueError("Missing or invalid collector provenance")
            by_source[sid] = {"origin": origin, "retrieved_at_utc": stamp}


def run_research_with_meta(company: str, ticker: str = None, mode: str = None) -> tuple:
    """Return the combined result and usable-source provenance, or None for unsupported input."""
    if company.strip().lower() not in JD_ALIASES:
        return {"company": company, "sources": [], "raw_data": []}, None

    if mode is None:
        mode = os.environ.get("EDGAR_CACHE_MODE", "auto")
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, got {mode!r}")

    result = {"company": JD_NAME, "sources": [], "raw_data": []}
    by_source = {}
    try:
        revenue = build_result_cached(
            company_name=JD_NAME,
            cik_int=1549802,
            tag="RevenueFromContractWithCustomerExcludingAssessedTax",
            unit="CNY",
            fiscal_year_end=FISCAL_YEAR_END,
            metric="Revenue",
            mode=mode,
        )
    except (RevenueCacheMiss, *OUTAGES):
        pass
    else:
        _merge(result, by_source, revenue, ownership=False)

    try:
        ownership = build_ownership_result_cached(
            company_name=JD_NAME, content_class="real", mode=mode,
        )
    except (OwnershipCacheMiss, *OUTAGES):
        pass
    else:
        _merge(result, by_source, ownership, ownership=True)

    origins = {p["origin"] for p in by_source.values()}
    times = {p["retrieved_at_utc"] for p in by_source.values()}
    filing_origins = {
        s["origin_id"] for s in result["sources"]
        if s["source_id"] in OWNERSHIP_IDS and s["source_id"] in by_source
    }
    return result, {
        "mode": mode,
        "origin": "mixed" if len(origins) > 1 else next(iter(origins), None),
        "retrieved_at_utc": next(iter(times)) if len(origins) == len(times) == 1 else None,
        "by_source": by_source,
        "coverage": {"revenue_available": "S01" in by_source,
                     "ownership_usable": len(filing_origins)},
    }


def run_research(company: str, ticker: str = None) -> dict:
    """Gather raw data for a company from multiple sources.

    Args:
        company: Company name (e.g. "JD.com, Inc.")
        ticker: Optional stock ticker for future HKEx support

    Returns:
        dict with keys: company (str), sources (list), raw_data (list)
    """
    return run_research_with_meta(company, ticker)[0]
