"""Regression tests for per-source provenance metric distinction (Hans Dec 16)."""
from src.agents.report_agent import generate_report


def test_different_origins_shows_metric_labels():
    """Different origins (live/cache) with same publisher → show metric labels."""
    data = {
        "company": "JD.com, Inc.",
        "sources": [
            {"source_id": "S01", "publisher": "JD.com, Inc.", "url": "https://sec.gov/1"},
            {"source_id": "html:123", "publisher": "JD.com, Inc.", "url": "https://sec.gov/2"},
            {"source_id": "html:456", "publisher": "Dada Nexus Limited", "url": "https://sec.gov/3"},
        ],
        "raw_data": [
            {"source_id": "S01", "metric": "Revenue", "value": 1000, "unit": "CNY", "fiscal_year_end": "2024-12-31", "error": None},
            {"source_id": "html:123", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09", "error": None},
            {"source_id": "html:456", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09-16", "error": None},
        ],
        "verified_facts": [],
        "contradictions": [],
        "risk_level": "low",
        "evidence": {
            "mode": "auto",
            "origin": "mixed",
            "retrieved_at_utc": None,
            "by_source": {
                "S01": {"origin": "live", "retrieved_at_utc": "2026-12-21T10:00:00+00:00"},
                "html:123": {"origin": "cache", "retrieved_at_utc": "2026-12-20T08:00:00+00:00"},
                "html:456": {"origin": "cache", "retrieved_at_utc": "2026-12-20T08:00:00+00:00"},
            },
            "coverage": {"revenue_available": True, "ownership_usable": 2},
        },
    }
    report = generate_report(data)
    
    # Check metric labels appear when publisher repeats
    assert "JD.com, Inc. (Revenue)" in report
    assert "JD.com, Inc. (Ownership)" in report
    assert "Dada Nexus Limited (Ownership)" in report
    
    # Check each has its own status
    assert "live" in report
    assert "cache" in report or "cached" in report
    
    # Check each has its own timestamp
    assert "2026-12-21T10:00:00+00:00" in report
    assert "2026-12-20T08:00:00+00:00" in report


def test_same_origin_different_times_shows_metric_labels():
    """Same origin but different retrieval times → show metric labels with timestamps."""
    data = {
        "company": "JD.com, Inc.",
        "sources": [
            {"source_id": "S01", "publisher": "JD.com, Inc.", "url": "https://sec.gov/1"},
            {"source_id": "html:123", "publisher": "JD.com, Inc.", "url": "https://sec.gov/2"},
        ],
        "raw_data": [
            {"source_id": "S01", "metric": "Revenue", "value": 1000, "unit": "CNY", "fiscal_year_end": "2024-12-31", "error": None},
            {"source_id": "html:123", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09", "error": None},
        ],
        "verified_facts": [],
        "contradictions": [],
        "risk_level": "low",
        "evidence": {
            "mode": "offline",
            "origin": "cache",
            "retrieved_at_utc": None,
            "by_source": {
                "S01": {"origin": "cache", "retrieved_at_utc": "2026-12-21T10:00:00+00:00"},
                "html:123": {"origin": "cache", "retrieved_at_utc": "2026-12-20T08:00:00+00:00"},
            },
            "coverage": {"revenue_available": True, "ownership_usable": 1},
        },
    }
    report = generate_report(data)
    
    # Check metric labels with different timestamps
    assert "JD.com, Inc. (Revenue)" in report
    assert "JD.com, Inc. (Ownership)" in report
    assert "2026-12-21T10:00:00+00:00" in report
    assert "2026-12-20T08:00:00+00:00" in report


def test_same_origin_same_time_no_duplication():
    """Same origin and same timestamp → show provenance once, no metric labels."""
    data = {
        "company": "JD.com, Inc.",
        "sources": [
            {"source_id": "S01", "publisher": "JD.com, Inc.", "url": "https://sec.gov/1"},
            {"source_id": "html:123", "publisher": "JD.com, Inc.", "url": "https://sec.gov/2"},
            {"source_id": "html:456", "publisher": "Dada Nexus Limited", "url": "https://sec.gov/3"},
        ],
        "raw_data": [
            {"source_id": "S01", "metric": "Revenue", "value": 1000, "unit": "CNY", "fiscal_year_end": "2024-12-31", "error": None},
            {"source_id": "html:123", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09", "error": None},
            {"source_id": "html:456", "metric": "jd_ownership_pct_of_dada", "value": 63.2, "unit": "percent", "event_date": "2024-09-16", "error": None},
        ],
        "verified_facts": [
            {
                "metric": "jd_ownership_pct_of_dada",
                "unit": "percent",
                "values": [63.2, 63.2],
                "source_ids": ["html:123", "html:456"],
                "source_count": 2,
                "agreement": True,
            }
        ],
        "contradictions": [],
        "risk_level": "low",
        "evidence": {
            "mode": "offline",
            "origin": "cache",
            "retrieved_at_utc": "2026-12-20T08:00:00+00:00",
            "by_source": {
                "S01": {"origin": "cache", "retrieved_at_utc": "2026-12-20T08:00:00+00:00"},
                "html:123": {"origin": "cache", "retrieved_at_utc": "2026-12-20T08:00:00+00:00"},
                "html:456": {"origin": "cache", "retrieved_at_utc": "2026-12-20T08:00:00+00:00"},
            },
            "coverage": {"revenue_available": True, "ownership_usable": 2},
        },
    }
    report = generate_report(data)
    
    # Shared provenance: single line, no metric labels
    assert "cached (SEC EDGAR), retrieved 2026-12-20T08:00:00+00:00" in report
    
    # Should NOT show per-source lines with metric labels
    assert "JD.com, Inc. (Revenue)" not in report
    assert "JD.com, Inc. (Ownership)" not in report
    
    # Timestamp appears exactly once in provenance context
    timestamps_in_provenance = report.split("**Evidence:**")[1].split("*Full report")[0].count("2026-12-20T08:00:00+00:00")
    assert timestamps_in_provenance == 1
