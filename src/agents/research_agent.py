"""Research Agent — collects data from HKEx and annual reports."""


def run_research(company: str) -> dict:
    """Gather raw data for a company from multiple sources.

    Args:
        company: Company name or ticker (e.g. "Tencent" or "0700.HK")

    Returns:
        dict with keys: company (str), sources (list), raw_data (list)

    TODO Week 1: implement HKEx scraper + PDF extractor here.
    """
    return {
        "company": company,
        "sources": [],
        "raw_data": [],
    }
