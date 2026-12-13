"""Orchestrator — wires all 4 agents in sequence."""

from src.agents.research_agent import run_research_with_meta
from src.agents.verification_agent import run_verification
from src.agents.risk_agent import run_risk_analysis
from src.agents.report_agent import generate_report


def analyze(company: str) -> str:
    """Run the full analysis pipeline for a company.

    Args:
        company: Company name or ticker

    Returns:
        Markdown report string
    """
    research, evidence = run_research_with_meta(company)
    verified = run_verification(research)
    risks = run_risk_analysis(verified)
    report_data = {**research, **verified, **risks, "evidence": evidence}
    return generate_report(report_data)
