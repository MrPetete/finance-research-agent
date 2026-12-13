"""Research Agent — collects data from HKEx and annual reports."""
import os

import src.config  # noqa: F401  loads .env (SEC_UA)
from src.tools.edgar_cache import build_result_cached


# Week 1 demo: exact aliases only (trimmed, case-insensitive). A bare word match would
# accept "JD Sports Fashion plc"; generalize in Week 2.
JD_ALIASES = {"jd", "jd.com", "jd.com, inc."}
JD_NAME = "JD.com, Inc."  # canonical name: all aliases share one cache entry


def run_research_with_meta(company: str, ticker: str = None, mode: str = None) -> tuple:
    """Like run_research, but also returns provenance: (result, meta).

    meta is None when no collector ran; otherwise {"origin": "live"|"cache",
    "retrieved_at_utc": original fetch time, ...}. It stays outside the result so the
    approved company/sources/raw_data schema is unchanged.
    mode: auto | refresh | offline, default from EDGAR_CACHE_MODE, else auto.
    """
    # shortcut: hardcoded JD.com demo for Week 1; generalize in Week 2
    if company.strip().lower() in JD_ALIASES:
        return build_result_cached(
            company_name=JD_NAME,
            cik_int=1549802,
            tag="RevenueFromContractWithCustomerExcludingAssessedTax",
            unit="CNY",
            fiscal_year_end="2024-12-31",
            metric="Revenue",
            mode=mode or os.environ.get("EDGAR_CACHE_MODE", "auto"),
        )
    return {"company": company, "sources": [], "raw_data": []}, None


def run_research(company: str, ticker: str = None) -> dict:
    """Gather raw data for a company from multiple sources.

    Args:
        company: Company name (e.g. "JD.com, Inc.")
        ticker: Optional stock ticker for future HKEx support

    Returns:
        dict with keys: company (str), sources (list), raw_data (list)
    """
    return run_research_with_meta(company, ticker)[0]
