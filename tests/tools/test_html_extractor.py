"""Offline tests for the real html_extractor functions (no network, no SEC_UA)."""
from src.tools import html_extractor as hx

META = hx.FILINGS["S01"]

ALL_THREE = (
    "In November 2022 we consolidated Dada; we held approximately 52% of the issued and "
    "outstanding shares of Dada Nexus Limited. On September 16, 2024, we acquired the Dada "
    "shares held by Walmart, and our ownership in Dada increased to 63.2%. As of December 31, "
    "2024, we owned approximately 63.4% of the issued and outstanding shares of Dada Nexus Limited."
)

SOURCE_KEYS = {"source_id", "origin_id", "document_type", "filing_date",
               "reporting_period_end", "currency", "content_class", "url"}
RAW_KEYS = {"source_id", "extraction_method", "metric", "value", "unit", "error"}


def test_september_acquisition_wins_over_52_and_63_4():
    pct, event_date, _, _, _, _ = hx.extract_ownership(ALL_THREE, "JD.com, Inc.")
    assert pct == 63.2
    assert event_date == "2024-09-16"


def test_success_schema():
    s, raw = hx.extract_filing("S01", META, ALL_THREE, content_class="synthetic")
    assert SOURCE_KEYS <= set(s) and RAW_KEYS <= set(raw)
    assert (raw["value"], raw["unit"], raw["error"]) == (63.2, "percent", None)
    assert raw["extraction_method"] == "html-regex" and "63.2%" in raw["excerpt"]
    assert "value_pct" not in raw
    assert s["content_class"] == "synthetic"  # invented text
    assert hx.extract_filing("S01", META, ALL_THREE)[0]["content_class"] == "real"
    assert s["currency"] is None and s["origin_id"] == "edgar:20f:0001193125-25-083473"
    assert raw["event_date"] == "2024-09-16"


def test_failure_schema():
    s, raw = hx.extract_filing("S01", META, "nothing relevant here", content_class="synthetic")
    assert SOURCE_KEYS <= set(s) and RAW_KEYS <= set(raw)
    assert raw["value"] is None and raw["error"].startswith("no_match")
    assert raw["unit"] == "percent" and raw["extraction_method"] == "html-regex"


def test_dada_6k_pattern():
    t = "On September 16, 2024, JD.com beneficially owned approximately 63.2% of the Company's total ordinary shares after acquiring shares from Walmart"
    pct, event_date, _, _, _, _ = hx.extract_ownership(t, "Dada Nexus Limited")
    assert pct == 63.2
    assert event_date == "2024-09-16"
