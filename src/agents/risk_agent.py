"""Risk Agent — classifies financial, regulatory, and market risks."""


def run_risk_analysis(data: dict) -> dict:
    """Analyze risks from verified data.

    Args:
        data: Output from run_verification() with keys: verified_facts, contradictions

    Returns:
        dict with keys: risk_level ("low"/"medium"/"high"), flags (list)

    P4 rule-based logic:
    - contradiction_rate = contradictions / (contradictions + verified_facts)
    - low: rate <= 0.33
    - medium: 0.33 < rate <= 0.66
    - high: rate > 0.66
    - Empty data (no facts, no contradictions) → low risk
    """
    verified_facts = data.get("verified_facts") or []
    contradictions = data.get("contradictions") or []
    
    flags = []
    for c in contradictions:
        metric = c.get("metric", "unknown")
        values = c.get("values", [])
        flags.append(f"Contradiction in {metric}: values {values}")
    
    total = len(verified_facts) + len(contradictions)
    if total == 0:
        return {"risk_level": "low", "flags": []}
    
    contradiction_rate = len(contradictions) / total
    
    if contradiction_rate <= 0.33:
        risk_level = "low"
    elif contradiction_rate <= 0.66:
        risk_level = "medium"
    else:
        risk_level = "high"
    
    return {
        "risk_level": risk_level,
        "flags": flags,
    }
