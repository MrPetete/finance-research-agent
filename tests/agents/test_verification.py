"""Tests for the rule-based verification agent (P3)."""
from src.agents.verification_agent import run_verification


def test_run_verification_returns_expected_shape():
    sample = {"company": "Test Corp", "sources": [], "raw_data": []}
    result = run_verification(sample)
    assert "verified_facts" in result
    assert "contradictions" in result
    assert isinstance(result["contradictions"], list)


def test_same_period_values_differ_more_than_10_percent_is_contradiction():
    """Same metric, period, unit; values differ >10% → contradiction."""
    data = {
        "company": "JD.com",
        "sources": [
            {"source_id": "S1", "publisher": "SEC", "document_type": "20-F", "filing_date": "2026-04-16", "url": "https://sec.gov/1"},
            {"source_id": "S2", "publisher": "News", "document_type": "article", "filing_date": "2026-04-17", "url": "https://news.com/1"},
        ],
        "raw_data": [
            {"source_id": "S1", "metric": "Revenue", "value": 1000, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
            {"source_id": "S2", "metric": "Revenue", "value": 1200, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
        ],
    }
    result = run_verification(data)
    assert len(result["contradictions"]) == 1
    c = result["contradictions"][0]
    assert c["metric"] == "Revenue"
    assert c["period"] == "2024-12-31"
    assert c["values"] == [1000, 1200]
    assert "10%" in c["rule"] or "0.10" in c["rule"] or "percent" in c["rule"].lower()


def test_equal_values_no_contradiction():
    """Same metric, period, unit, equal values → no contradiction."""
    data = {
        "company": "JD.com",
        "sources": [
            {"source_id": "S1", "publisher": "SEC", "document_type": "20-F", "url": "https://sec.gov/1"},
            {"source_id": "S2", "publisher": "News", "document_type": "article", "url": "https://news.com/1"},
        ],
        "raw_data": [
            {"source_id": "S1", "metric": "Revenue", "value": 1000, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
            {"source_id": "S2", "metric": "Revenue", "value": 1000, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
        ],
    }
    result = run_verification(data)
    assert result["contradictions"] == []


def test_different_periods_no_contradiction():
    """Same metric and unit, different fiscal periods → not comparable."""
    data = {
        "company": "JD.com",
        "sources": [
            {"source_id": "S1", "publisher": "SEC", "document_type": "20-F", "url": "https://sec.gov/1"},
            {"source_id": "S2", "publisher": "SEC", "document_type": "20-F", "url": "https://sec.gov/2"},
        ],
        "raw_data": [
            {"source_id": "S1", "metric": "Revenue", "value": 1158819000000, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
            {"source_id": "S2", "metric": "Revenue", "value": 1309085000000, "unit": "CNY", "fiscal_year_end": "2025-12-31"},
        ],
    }
    result = run_verification(data)
    assert result["contradictions"] == []


def test_one_source_only_no_contradiction():
    """One source only → nothing to compare."""
    data = {
        "company": "JD.com",
        "sources": [{"source_id": "S1", "publisher": "SEC", "document_type": "20-F", "url": "https://sec.gov/1"}],
        "raw_data": [
            {"source_id": "S1", "metric": "Revenue", "value": 1000, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
        ],
    }
    result = run_verification(data)
    assert result["contradictions"] == []


def test_different_metrics_no_contradiction():
    """Revenue vs ownership % → different metrics, not comparable."""
    data = {
        "company": "JD.com",
        "sources": [
            {"source_id": "S1", "publisher": "SEC", "document_type": "20-F", "url": "https://sec.gov/1"},
            {"source_id": "S2", "publisher": "SEC", "document_type": "6-K", "url": "https://sec.gov/2"},
        ],
        "raw_data": [
            {"source_id": "S1", "metric": "Revenue", "value": 1000, "unit": "CNY", "fiscal_year_end": "2024-12-31"},
            {"source_id": "S2", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09-16"},
        ],
    }
    result = run_verification(data)
    assert result["contradictions"] == []


def test_html_extractor_two_documents_same_ownership_percent():
    """JD 20-F and Dada 6-K both state 63.2% ownership → agreement, no contradiction."""
    data = {
        "company": "JD.com",
        "sources": [
            {"source_id": "S01", "publisher": "JD.com, Inc.", "document_type": "20-F", "filing_date": "2025-04-17", "url": "https://sec.gov/jd"},
            {"source_id": "S02", "publisher": "Dada Nexus Limited", "document_type": "6-K", "filing_date": "2024-09-16", "url": "https://sec.gov/dada"},
        ],
        "raw_data": [
            {"source_id": "S01", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09-16"},
            {"source_id": "S02", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09-16"},
        ],
    }
    result = run_verification(data)
    assert result["contradictions"] == []
    assert len(result["verified_facts"]) == 1
    assert result["verified_facts"][0]["values"] == [63.2, 63.2]
    assert result["verified_facts"][0]["agreement"] is True


def test_html_extractor_two_documents_disagree_on_ownership():
    """JD 20-F says 63.2%, Dada 6-K says 75% → contradiction (differ by >10%)."""
    data = {
        "company": "JD.com",
        "sources": [
            {"source_id": "S01", "publisher": "JD.com, Inc.", "document_type": "20-F", "url": "https://sec.gov/jd"},
            {"source_id": "S02", "publisher": "Dada Nexus Limited", "document_type": "6-K", "url": "https://sec.gov/dada"},
        ],
        "raw_data": [
            {"source_id": "S01", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09-16"},
            {"source_id": "S02", "metric": "jd_ownership_pct_of_dada", "value": 75.0, "unit": "percent", "event_date": "2024-09-16"},
        ],
    }
    result = run_verification(data)
    assert len(result["contradictions"]) == 1
    c = result["contradictions"][0]
    assert c["metric"] == "jd_ownership_pct_of_dada"
    assert set(c["values"]) == {63.2, 75.0}


def test_fiscal_year_and_event_on_same_date_are_not_compared():
    data = {
        "company": "JD.com",
        "sources": [{"source_id": "S01"}, {"source_id": "S02"}],
        "raw_data": [
            {"source_id": "S01", "metric": "m", "value": 100, "unit": "percent", "fiscal_year_end": "2024-09-16"},
            {"source_id": "S02", "metric": "m", "value": 200, "unit": "percent", "event_date": "2024-09-16"},
        ],
    }
    assert run_verification(data)["contradictions"] == []


def test_duplicate_source_ids_are_rejected():
    import pytest
    data = {"company": "JD.com", "sources": [{"source_id": "S01"}, {"source_id": "S01"}], "raw_data": []}
    with pytest.raises(ValueError, match="S01"):
        run_verification(data)


def test_contradiction_from_synthetic_source_is_marked():
    data = {
        "company": "JD.com",
        "sources": [{"source_id": "S01", "content_class": "real"}, {"source_id": "S02", "content_class": "synthetic"}],
        "raw_data": [
            {"source_id": "S01", "metric": "m", "value": 63.2, "unit": "percent", "event_date": "2024-09-16"},
            {"source_id": "S02", "metric": "m", "value": 80.0, "unit": "percent", "event_date": "2024-09-16"},
        ],
    }
    c = run_verification(data)["contradictions"][0]
    assert c["synthetic"] is True and c["period_type"] == "event"
