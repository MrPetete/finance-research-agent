import pytest

from src.agents.research_agent import run_research
from src.crew import run_crew


def test_unknown_company_gets_empty_result():
    assert run_research("Jdsports plc")["raw_data"] == []


@pytest.mark.integration
def test_crew_runs_end_to_end():
    report = run_crew("JD.com, Inc.")
    assert report.startswith("# JD.com, Inc.")
