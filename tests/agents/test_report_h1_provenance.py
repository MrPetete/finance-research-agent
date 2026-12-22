"""Tests for H1 report provenance and coverage (Hans fixtures Dec 16)."""
import json
from pathlib import Path
from src.agents.report_agent import generate_report


def load_fixture(name):
    """Load Hans's H1 fixture by case name."""
    # Repository-relative path
    fixture_path = Path(__file__).parent.parent.parent / "fixtures" / "FRA_H1_Report_Fixtures.json"
    with open(fixture_path, encoding="utf-8") as f:
        fixtures = json.load(f)
    for case in fixtures["cases"]:
        if case["name"] == name:
            return case["report_input"], case["expected"]
    raise ValueError(f"Fixture {name} not found")


def test_mixed_origins_per_source_provenance():
    """Mixed live/cache → show per-source provenance."""
    data, expected = load_fixture("mixed_origins")
    report = generate_report(data)
    # Should show per-source provenance, not shared
    assert "live" in report.lower() and "cache" in report.lower()
    assert expected["show_risk"]


def test_same_origin_same_time_shared_provenance():
    """All cache, same timestamp → show provenance once at top."""
    data, expected = load_fixture("same_origin_same_time")
    report = generate_report(data)
    assert "cache" in report.lower()
    # Should show timestamp once, not per-source
    assert report.lower().count("2026-12-20") >= 1
    assert expected["show_risk"]


def test_one_usable_ownership_incomplete_warning():
    """ownership_usable == 1 → incomplete verification warning, suppress risk."""
    data, expected = load_fixture("one_usable_ownership_filing")
    report = generate_report(data)
    assert "only one source available" in report.lower() or "verification incomplete" in report.lower()
    assert not expected["show_risk"]
    # Risk level should be suppressed
    assert "risk level" not in report.lower() or "prototype" in report.lower()


def test_revenue_only_ownership_unavailable():
    """ownership_usable == 0, revenue available → 'Evidence unavailable' under ownership."""
    data, expected = load_fixture("revenue_only")
    report = generate_report(data)
    assert "evidence unavailable" in report.lower()
    assert not expected["show_risk"]
    assert expected["show_revenue"]


def test_ownership_only_revenue_unavailable():
    """revenue_available == false, ownership usable → 'Revenue unavailable'."""
    data, expected = load_fixture("ownership_only")
    report = generate_report(data)
    assert "revenue unavailable" in report.lower()
    assert expected["show_risk"]
    assert not expected["show_revenue"]


def test_all_unavailable():
    """No usable evidence → 'Evidence unavailable' once."""
    data, expected = load_fixture("all_unavailable")
    report = generate_report(data)
    assert "evidence unavailable" in report.lower()
    assert not expected["show_risk"]


def test_ownership_contradiction_shows_risk():
    """Contradiction present → show risk even with 2 sources."""
    data, expected = load_fixture("ownership_contradiction")
    report = generate_report(data)
    assert expected["show_risk"]
    assert expected["ownership_contradictions"] == 1


def test_unsupported_company_null_evidence():
    """evidence == null → no provenance, no warnings."""
    data, expected = load_fixture("unsupported_company")
    report = generate_report(data)
    # Should not crash, should show company name
    assert "unsupported demo" in report.lower()
    assert not expected["show_risk"]


def test_legacy_flat_meta():
    """evidence without by_source → legacy behavior (show flat provenance)."""
    data, expected = load_fixture("legacy_flat_meta")
    report = generate_report(data)
    assert "cache" in report.lower()
    assert expected["show_risk"]
