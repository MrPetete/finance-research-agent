"""Verification Agent — cross-checks facts, detects contradictions."""


def run_verification(data: dict) -> dict:
    """Cross-verify collected data and flag contradictions.

    Args:
        data: Output from run_research()

    Returns:
        dict with keys: verified_facts (list), contradictions (list)

    TODO Week 2: implement contradiction detection algorithm here.
    """
    return {
        "verified_facts": [],
        "contradictions": [],
    }
