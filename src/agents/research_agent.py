"""Research Agent — collects data from HKEx and annual reports."""
import src.config  # noqa: F401  loads .env (SEC_UA)
from src.tools.edgar_collector import build_result


# Week 1 demo: exact aliases only (trimmed, case-insensitive). A bare word match would
# accept "JD Sports Fashion plc"; generalize in Week 2.
JD_ALIASES = {"jd", "jd.com", "jd.com, inc."}


def run_research(company: str, ticker: str = None) -> dict:
    """Gather raw data for a company from multiple sources.

    Args:
        company: Company name (e.g. "JD.com, Inc.")
        ticker: Optional stock ticker for future HKEx support

    Returns:
        dict with keys: company (str), sources (list), raw_data (list)
    """
    # shortcut: hardcoded JD.com demo for Week 1; generalize in Week 2
    if company.strip().lower() in JD_ALIASES:
        return build_result(
            company_name=company,
            cik_int=1549802,
            tag="RevenueFromContractWithCustomerExcludingAssessedTax",
            unit="CNY",
            fiscal_year_end="2024-12-31",
            metric="Revenue"
        )
    return {"company": company, "sources": [], "raw_data": []}
