"""Unit tests for EDGAR collector (offline, no network calls)."""
import pytest
from src.tools import edgar_collector as ec
from src.tools.edgar_collector import xbrl_annual_value, latest_annual_accn


def test_xbrl_annual_value_finds_match():
    """Test XBRL extraction with synthetic companyfacts."""
    facts = {
        "facts": {
            "us-gaap": {
                "Revenue": {
                    "label": "Revenue",
                    "units": {
                        "CNY": [
                            {"end": "2025-12-31", "fp": "FY", "form": "20-F", "val": 1309085000000, "filed": "2026-04-16", "accn": "0001193125-26-157870"},
                            {"end": "2024-12-31", "fp": "FY", "form": "20-F", "val": 1158819000000, "filed": "2025-04-17", "accn": "0001193125-25-083473"},
                        ]
                    }
                }
            }
        }
    }
    result = xbrl_annual_value(facts, "Revenue", "CNY", "2025-12-31")
    assert result["val"] == 1309085000000
    assert result["fp"] == "FY"
    assert result["accn"] == "0001193125-26-157870"


def test_xbrl_annual_value_missing_raises():
    """Test KeyError when fiscal year not found."""
    facts = {
        "facts": {
            "us-gaap": {
                "Revenue": {
                    "units": {
                        "CNY": [
                            {"end": "2024-12-31", "fp": "FY", "form": "20-F", "val": 1158819000000, "filed": "2025-04-17", "accn": "0001193125-25-083473"},
                        ]
                    }
                }
            }
        }
    }
    with pytest.raises(KeyError, match="No FY entry"):
        xbrl_annual_value(facts, "Revenue", "CNY", "2025-12-31")


def test_xbrl_wrong_unit_raises():
    """Test KeyError when unit not found."""
    facts = {
        "facts": {
            "us-gaap": {
                "Revenue": {
                    "units": {
                        "CNY": [
                            {"end": "2025-12-31", "fp": "FY", "form": "20-F", "val": 1309085000000, "filed": "2026-04-16", "accn": "0001193125-26-157870"},
                        ]
                    }
                }
            }
        }
    }
    with pytest.raises(KeyError):
        xbrl_annual_value(facts, "Revenue", "USD", "2025-12-31")


def test_latest_annual_accn():
    """Test latest annual form extraction from submissions."""
    subs = {
        "filings": {
            "recent": {
                "form": ["8-K", "20-F", "6-K", "20-F"],
                "filingDate": ["2026-05-01", "2026-04-16", "2025-03-01", "2025-04-17"],
                "reportDate": ["2026-05-01", "2025-12-31", "2025-03-01", "2024-12-31"],
                "accessionNumber": ["0001-26-999", "0001193125-26-157870", "0001-25-050", "0001193125-25-083473"],
            }
        }
    }
    accn, filed, period = latest_annual_accn(subs, form="20-F")
    assert accn == "0001193125-26-157870"
    assert filed == "2026-04-16"
    assert period == "2025-12-31"


def test_latest_annual_accn_missing_form():
    """Test ValueError when form not found."""
    subs = {
        "filings": {
            "recent": {
                "form": ["8-K", "6-K"],
                "filingDate": ["2025-05-01", "2025-03-01"],
                "reportDate": ["2025-05-01", "2025-03-01"],
                "accessionNumber": ["0001-25-999", "0001-25-050"],
            }
        }
    }
    with pytest.raises(ValueError, match="No 20-F found"):
        latest_annual_accn(subs, form="20-F")


TAG = "RevenueFromContractWithCustomerExcludingAssessedTax"


def _fake(monkeypatch):
    """Latest 20-F (FY2025) differs from the filing that supplies the FY2024 value."""
    subs = {"name": "JD.com, Inc.", "filings": {"recent": {
        "form": ["20-F", "20-F"],
        "filingDate": ["2026-04-16", "2025-04-17"],
        "reportDate": ["2025-12-31", "2024-12-31"],
        "accessionNumber": ["0001193125-26-157870", "0001193125-25-083473"],
        "primaryDocument": ["new20f.htm", "old20f.htm"],
    }}}
    facts = {"facts": {"us-gaap": {TAG: {"label": "Revenue", "units": {"CNY": [
        {"end": "2024-12-31", "fp": "FY", "form": "20-F", "val": 1158819000000,
         "filed": "2025-04-17", "accn": "0001193125-25-083473"}]}}}}}
    monkeypatch.setattr(ec, "get_submissions", lambda cik: subs)
    monkeypatch.setattr(ec, "get_companyfacts", lambda cik: facts)


def test_build_result_traceability_uses_matched_filing(monkeypatch):
    _fake(monkeypatch)
    r = ec.build_result("JD.com, Inc.", 1549802, TAG, "CNY", "2024-12-31", content_class="synthetic")
    assert set(r) == {"company", "sources", "raw_data"}
    s, raw = r["sources"][0], r["raw_data"][0]
    old = "0001193125-25-083473"
    assert old in s["origin_id"] and s["origin_id"] == f"edgar:20f:{old}"
    assert s["accession_number"] == old
    assert s["filing_date"] == "2025-04-17"
    assert s["reporting_period_end"] == "2024-12-31"
    assert s["document_type"] == "20-F"
    assert s["url"].endswith("/000119312525083473/old20f.htm")
    assert "157870" not in str(s)  # latest filing must not leak in
    assert s["currency"] == "CNY"
    assert s["content_class"] == "synthetic"  # invented fixture, not SEC evidence
    assert (raw["extraction_method"], raw["metric"], raw["value"], raw["unit"], raw["error"]) == (
        "xbrl", "net_revenue", 1158819000000, "CNY", None)
    assert raw["event_date"] is None and s["event_date"] is None


def test_default_content_class_real_and_invalid_rejected(monkeypatch):
    _fake(monkeypatch)
    assert ec.build_result("JD.com, Inc.", 1549802, TAG, "CNY", "2024-12-31")["sources"][0]["content_class"] == "real"
    with pytest.raises(ValueError, match="content_class"):
        ec.build_result("JD.com, Inc.", 1549802, TAG, "CNY", "2024-12-31", content_class="fake")


def test_filing_absent_from_recent_falls_back_to_accession_index(monkeypatch):
    _fake(monkeypatch)
    subs = ec.get_submissions(1)
    subs["filings"]["recent"] = {k: [] for k in subs["filings"]["recent"]}  # matched filing no longer listed
    monkeypatch.setattr(ec, "get_submissions", lambda cik: subs)
    s = ec.build_result("JD.com, Inc.", 1549802, TAG, "CNY", "2024-12-31", content_class="synthetic")["sources"][0]
    assert s["url"] == "https://www.sec.gov/Archives/edgar/data/1549802/000119312525083473/0001193125-25-083473-index.htm"
    assert "browse-edgar" not in s["url"] and s["accession_number"] == "0001193125-25-083473"


def test_build_result_failure_keeps_schema(monkeypatch):
    _fake(monkeypatch)
    r = ec.build_result("JD.com, Inc.", 1549802, TAG, "CNY", "2023-12-31", content_class="synthetic")
    s, raw = r["sources"][0], r["raw_data"][0]
    for k in ("source_id", "origin_id", "document_type", "filing_date",
              "reporting_period_end", "currency", "content_class", "url"):
        assert k in s
    for k in ("source_id", "extraction_method", "metric", "value", "unit", "error"):
        assert k in raw
    assert raw["value"] is None and raw["error"].startswith("no_xbrl_value")


def test_currency_only_for_monetary_units(monkeypatch):
    _fake(monkeypatch)
    r = ec.build_result("JD.com, Inc.", 1549802, TAG, "shares", "2023-12-31", metric="x", content_class="synthetic")
    assert r["sources"][0]["currency"] is None


def test_no_ua_needed_on_import_but_required_for_requests(monkeypatch):
    monkeypatch.delenv("SEC_UA", raising=False)
    with pytest.raises(EnvironmentError, match="SEC_UA"):
        ec._get("https://data.sec.gov/never-called")  # fails before any network I/O


@pytest.mark.parametrize("ua", ["", "FinanceResearchAgent contact@example.com", "YourApp your@email.com", "NoEmailHere"])
def test_placeholder_ua_rejected(monkeypatch, ua):
    from src.tools.sec_ua import sec_user_agent
    monkeypatch.setenv("SEC_UA", ua)
    with pytest.raises(EnvironmentError):
        sec_user_agent()


def test_real_ua_accepted(monkeypatch):
    from src.tools.sec_ua import sec_user_agent
    monkeypatch.setenv("SEC_UA", "HansResearch hans@hansresearch.org")
    assert sec_user_agent() == "HansResearch hans@hansresearch.org"
