"""Orchestrator — wires all 4 agents in sequence."""

import hashlib
import json
import os
from pathlib import Path

from src.tools.annual_preview import preview
from src.tools.company_directory import CompanyDirectory
from src.agents.research_agent import run_research_with_meta
from src.agents.verification_agent import run_verification
from src.agents.risk_agent import run_risk_analysis
from src.agents.report_agent import generate_report


def reviewed_lookup(company: str) -> dict:
    """Read only the operator-configured offline snapshot, never a user-supplied path."""
    root = Path(os.environ["SEC_REVIEW_DIR"])
    if (not root.is_absolute() or os.getenv("EDGAR_CACHE_MODE") != "offline"
            or Path(os.environ["EDGAR_CACHE_DIR"]).resolve() != (root / "revenue").resolve()):
        raise ValueError("Expected the reviewed offline revenue cache")
    payload = (root / "SEC_recheck.json").read_bytes()
    if hashlib.sha256(payload).hexdigest() != os.environ["SEC_REVIEW_SHA256"]:
        raise ValueError("Unexpected review summary")
    summary = json.loads(payload)
    directory = CompanyDirectory.from_file(
        root / "directory.json", expected_sha256=summary["responses"]["directory"]["sha256"]
    )
    return preview(directory, company, summary=summary, include_ownership=True)


def analyze_company(company: str) -> dict:
    """Keep the original collector unless an offline review was explicitly configured."""
    if "SEC_REVIEW_DIR" in os.environ:
        view = reviewed_lookup(company)
        lookup = view["lookup"]
        if not lookup["analysis_supported"]:
            return {"lookup": lookup}
        research, evidence = view["result"], view["meta"]
        research = {**research, "lookup": lookup}
    else:
        research, evidence = run_research_with_meta(company)
    verified = run_verification(research)
    risks = run_risk_analysis(verified)
    return {**research, **verified, **risks, "evidence": evidence}


def lookup_message(lookup):
    if lookup["status"] in {"ambiguous", "specify_ticker", "identity_conflict"}:
        return "This name does not identify a unique listing. Enter the exact ticker instead."
    if lookup["status"] != "matched":
        return "No listing found. Check the spelling or enter an exact ticker."
    if lookup.get("analysis_status") == "pending_validation":
        return f"{lookup['name']}: analysis pending. No validated evidence is available in this snapshot."
    return f"{lookup['name']} (CIK {lookup['cik']}) was identified, but financial analysis is not supported."


def analyze(company: str) -> str:
    """Run the full analysis pipeline and return a Markdown report."""
    state = analyze_company(company)
    if not state.get("lookup", {}).get("analysis_supported", True):
        return lookup_message(state["lookup"])
    return generate_report(state)