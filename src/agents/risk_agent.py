"""Risk Agent — classifies financial, regulatory, and market risks."""


def run_risk_analysis(data: dict) -> dict:
    """Analyze risks from verified data.

    Args:
        data: Output from run_verification()

    Returns:
        dict with keys: risk_level ("low"/"medium"/"high"), flags (list)

    TODO Week 2: implement risk classification rules here.
    """
    return {
        "risk_level": "low",
        "flags": [],
    }
