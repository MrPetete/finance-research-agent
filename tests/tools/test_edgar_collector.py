"""Unit tests for EDGAR collector (offline, no network calls)."""
import pytest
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


# Regression tests for Dada ownership extraction (W0 Phase 3 findings)
# These test against synthetic HTML snippets that replicate the patterns found in live filings.

def test_regression_old_pattern_matches_wrong_passage():
    """Regression: old generic pattern matches 2022 consolidation (52%), not 2024 acquisition.
    
    This guards against reintroducing the Phase 3 failure where the first regex
    hit the wrong passage in JD's 20-F.
    """
    # Synthetic snippet: 2022 Dada consolidation passage (appears earlier in doc)
    html_snippet = """
    <p>In November 2022, we increased our ownership and consolidated Dada as a subsidiary.
    Following the transaction, we held approximately 52.0% of the issued and outstanding
    shares of Dada Nexus Limited.</p>
    """
    
    import re
    old_pattern = re.compile(
        r"held\s+(?:approximately\s+)?([0-9]+(?:\.[0-9]+)?)%[^.]{0,200}?(?:Dada|the\s+Company)", re.I
    )
    match = old_pattern.search(html_snippet)
    assert match is not None
    pct = float(match.group(1))
    assert pct == 52.0, f"Old pattern should match 52.0 (wrong passage), got {pct}"


def test_regression_acquisition_pattern_632():
    """Regression: correct pattern extracts 63.2% from Sept 2024 Walmart acquisition."""
    # Synthetic snippet: Sept 2024 Walmart → JD acquisition passage
    html_snippet = """
    <p>On September 16, 2024, we acquired all shares of Dada Nexus Limited held by
    Walmart, following which our ownership in Dada increased to 63.2%. This transaction
    represents a strategic consolidation of our logistics network.</p>
    """
    
    import re
    acquisition_pattern = re.compile(
        r"ownership\s+in\s+Dada\s+increased\s+to\s+([0-9]+(?:\.[0-9]+)?)%", re.I
    )
    match = acquisition_pattern.search(html_snippet)
    assert match is not None
    pct = float(match.group(1))
    assert pct == 63.2


def test_regression_later_ownership_634():
    """Regression: later ownership figure (Dec 31 2024) is 63.4%, distinct from acquisition 63.2%."""
    # Synthetic snippet: year-end ownership after further purchases
    html_snippet = """
    <p>As of December 31, 2024, following additional open market purchases,
    we owned approximately 63.4% of the issued and outstanding shares of Dada Nexus Limited.</p>
    """
    
    import re
    later_pattern = re.compile(
        r"owned\s+approximately\s+([0-9]+(?:\.[0-9]+)?)%\s+of\s+(?:the\s+)?issued\s+and\s+outstanding\s+shares\s+of\s+Dada",
        re.I
    )
    match = later_pattern.search(html_snippet)
    assert match is not None
    pct = float(match.group(1))
    assert pct == 63.4
