"""Integration tests for EDGAR collector (live network calls).

Run with: pytest tests/integration/ -v -m integration
Requires: SEC_UA environment variable set to your contact email.
Skip in CI: pytest -m "not integration"
"""
import pytest
from src.tools.edgar_collector import build_result


def _assert_jd_evidence(result, year):
    source, = result["sources"]
    raw, = result["raw_data"]
    acc = raw["accession_number"]
    assert acc and source["accession_number"] == acc
    assert source["filing_date"] == raw["filed"]
    assert raw["metric"] == "Revenue" and raw["fiscal_year_start"] == f"{year}-01-01"
    assert source["reporting_period_end"] == raw["fiscal_year_end"] == f"{year}-12-31"
    assert source["url"].startswith(f"https://www.sec.gov/Archives/edgar/data/1549802/{acc.replace('-', '')}/")


@pytest.mark.integration
def test_jd_fy2025_revenue_extraction():
    """Test live EDGAR API: JD.com FY2025 net revenue.
    
    Expected: CNY 1,309,085,000,000 (extracted from XBRL companyfacts).
    """
    result = build_result(
        company_name="JD.com, Inc.",
        cik_int=1549802,
        tag="RevenueFromContractWithCustomerExcludingAssessedTax",
        unit="CNY",
        metric="Revenue",
        fiscal_year_end="2025-12-31",
    )
    _assert_jd_evidence(result, 2025)
    
    assert result["company"] == "JD.com, Inc."
    assert len(result["sources"]) == 1
    assert len(result["raw_data"]) == 1
    
    source = result["sources"][0]
    assert source["source_id"] == "S01"
    assert source["cik"] == "1549802"
    assert source["content_class"] == "real"
    assert "edgar:20f:" in source["origin_id"]
    
    raw = result["raw_data"][0]
    assert raw["unit"] == "CNY"
    assert raw["fiscal_year_end"] == "2025-12-31"
    assert raw["value"] == 1309085000000
    assert raw["value_millions"] == 1309085


@pytest.mark.integration
def test_jd_fy2024_revenue_extraction():
    """Test live EDGAR API: JD.com FY2024 net revenue.
    
    Expected: CNY 1,158,819,000,000.
    """
    result = build_result(
        company_name="JD.com, Inc.",
        cik_int=1549802,
        tag="RevenueFromContractWithCustomerExcludingAssessedTax",
        unit="CNY",
        metric="Revenue",
        fiscal_year_end="2024-12-31",
    )
    _assert_jd_evidence(result, 2024)
    
    raw = result["raw_data"][0]
    assert raw["unit"] == "CNY"
    assert raw["fiscal_year_end"] == "2024-12-31"
    assert raw["value"] == 1158819000000
    assert raw["value_millions"] == 1158819
