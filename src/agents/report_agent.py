"""Report Agent — synthesizes all findings into a cited markdown report."""


def generate_report(data: dict) -> str:
    """Generate a markdown report from all agent outputs.

    Args:
        data: Combined output from all agents, must include 'company' key

    Returns:
        Markdown-formatted report string

    TODO Week 2: implement full report generation with citations here.
    """
    company = data.get("company", "Unknown")
    risk_level = data.get("risk_level", "unknown")
    ev = data.get("evidence")
    ev_line = ""
    if ev:
        label = "cached" if ev.get("origin") == "cache" else "live"
        ev_line = f"**Evidence:** {label} (SEC EDGAR), retrieved {ev.get('retrieved_at_utc', 'unknown')}\n\n"
    return f"# {company} — Research Report\n\n{ev_line}**Risk Level:** {risk_level}\n\n*Full report coming in Week 2.*\n"
