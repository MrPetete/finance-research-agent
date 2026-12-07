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
    return f"# {company} — Research Report\n\n**Risk Level:** {risk_level}\n\n*Full report coming in Week 2.*\n"
