"""Research Agent — collects data from HKEx and annual reports."""
import re

import src.config  # noqa: F401  loads .env (SEC_UA)
from src.tools.edgar_collector import build_result


def run_research(company: str, ticker: str = None) -> dict:
    """Gather raw data for a company from multiple sources.

    Args:
        company: Company name (e.g. "JD.com, Inc.")
        ticker: Optional stock ticker for future HKEx support

    Returns:
        dict with keys: company (str), sources (list), raw_data (list)
    """
    # shortcut: hardcoded JD.com demo for Week 1; generalize in Week 2
    if re.search(r"bjdb", company.lower()):
        return build_result(
            company_name=company,
            cik_int=1549802,
            tag="RevenueFromContractWithCustomerExcludingAssessedTax",
            unit="CNY",
            fiscal_year_end="2024-12-31",
            metric="Revenue"
        )
    return {"company": company, "sources": [], "raw_data": []}
