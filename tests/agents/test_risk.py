"""Tests for the risk agent (P4)."""
from src.agents.risk_agent import run_risk_analysis


def test_run_risk_analysis_returns_expected_shape():
    sample = {"verified_facts": [], "contradictions": []}
    result = run_risk_analysis(sample)
    assert result["risk_level"] in ("low", "medium", "high")
    assert "flags" in result
    assert isinstance(result["flags"], list)


def test_no_contradictions_low_risk():
    """No contradictions → low risk."""
    data = {
        "verified_facts": [
            {"metric": "Revenue", "value": 1000, "source_count": 2}
        ],
        "contradictions": [],
    }
    result = run_risk_analysis(data)
    assert result["risk_level"] == "low"
    assert result["flags"] == []


def test_one_contradiction_one_fact_medium_risk():
    """1 contradiction, 1 fact → 50% contradiction rate → medium."""
    data = {
        "verified_facts": [{"metric": "Revenue", "value": 1000, "source_count": 2}],
        "contradictions": [{"metric": "Profit", "values": [100, 200]}],
    }
    result = run_risk_analysis(data)
    assert result["risk_level"] == "medium"
    assert len(result["flags"]) == 1
    assert "Profit" in result["flags"][0]


def test_two_contradictions_no_facts_high_risk():
    """2 contradictions, 0 facts → 100% contradiction rate → high."""
    data = {
        "verified_facts": [],
        "contradictions": [
            {"metric": "Revenue", "values": [1000, 1200]},
            {"metric": "Profit", "values": [100, 200]},
        ],
    }
    result = run_risk_analysis(data)
    assert result["risk_level"] == "high"
    assert len(result["flags"]) == 2


def test_one_contradiction_three_facts_low_risk():
    """1 contradiction, 3 facts → 25% contradiction rate → low."""
    data = {
        "verified_facts": [
            {"metric": "Revenue", "value": 1000, "source_count": 2},
            {"metric": "Assets", "value": 5000, "source_count": 2},
            {"metric": "Employees", "value": 10000, "source_count": 2},
        ],
        "contradictions": [{"metric": "Profit", "values": [100, 200]}],
    }
    result = run_risk_analysis(data)
    assert result["risk_level"] == "low"
    assert len(result["flags"]) == 1


def test_empty_data_low_risk():
    """No facts, no contradictions → low risk (nothing to analyze)."""
    data = {"verified_facts": [], "contradictions": []}
    result = run_risk_analysis(data)
    assert result["risk_level"] == "low"
    assert result["flags"] == []
