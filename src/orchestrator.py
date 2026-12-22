"""Orchestrator — wires all 4 agents in sequence."""

from src.agents.research_agent import run_research_with_meta
from src.agents.verification_agent import run_verification
from src.agents.risk_agent import run_risk_analysis
from src.agents.report_agent import generate_report


def analyze_company(company: str) -> dict:
    """Run the pipeline and return its evidence, comparisons, and risk data."""
    research, evidence = run_research_with_meta(company)
    verified = run_verification(research)
    risks = run_risk_analysis(verified)
    return {**research, **verified, **risks, "evidence": evidence}


def analyze(company: str) -> str:
    """Run the full analysis pipeline and return a Markdown report."""
    return generate_report(analyze_company(company))
