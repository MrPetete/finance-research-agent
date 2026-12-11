"""CrewAI layer: four agents, each calling its plain-Python function through a tool."""
from crewai import Agent, Crew, LLM, Process, Task
from crewai.tools import tool

from src.agents.report_agent import generate_report
from src.agents.research_agent import run_research_with_meta
from src.agents.risk_agent import run_risk_analysis
from src.agents.verification_agent import run_verification
from src.config import settings


def run_crew_state(company: str, ticker: str = None) -> dict:
    if not (settings.llm_api_key and settings.model_fast):
        raise RuntimeError("Set LLM_API_KEY and MODEL_FAST in .env (copy .env.example)")
    # tools share data through this dict, so the LLM never has to copy JSON
    state = {}

    @tool("collect_company_data")
    def collect() -> str:
        """Collect filing data for the company. Returns a short status line."""
        result, meta = run_research_with_meta(company, ticker)
        state.update(result)
        state["evidence"] = meta
        return f"collected {len(state['raw_data'])} data points from {len(state['sources'])} sources"

    @tool("verify_company_data")
    def verify() -> str:
        """Cross-check the collected data. Returns a short status line."""
        state.update(run_verification(state))
        return f"{len(state['contradictions'])} contradictions found"

    @tool("assess_risk")
    def assess() -> str:
        """Classify risk from the verified data. Returns a short status line."""
        state.update(run_risk_analysis(state))
        return f"risk level: {state['risk_level']}"

    @tool("write_report")
    def write() -> str:
        """Write the final markdown report. Returns the report text."""
        state["report"] = generate_report(state)
        return state["report"]

    llm = LLM(model=settings.model_fast, api_key=settings.llm_api_key,
              base_url=settings.llm_base_url, temperature=0)

    steps = [
        ("Research Analyst", "collect the data", collect),
        ("Data Verifier", "verify the data", verify),
        ("Risk Analyst", "assess the risk", assess),
        ("Report Writer", "write the report", write),
    ]
    agents, tasks = [], []
    for role, goal, t in steps:
        a = Agent(role=role, goal=f"{goal} for {company}", backstory=f"You are the {role}.",
                  tools=[t], llm=llm, allow_delegation=False, verbose=False)
        agents.append(a)
        tasks.append(Task(description=f"Call the {t.name} tool exactly once for {company}, then reply with its output.",
                          expected_output="The tool output.", agent=a))
    Crew(agents=agents, tasks=tasks, process=Process.sequential, verbose=False, tracing=False).kickoff()
    # shortcut: the report comes from state, not the LLM reply, so a chatty model cannot alter it
    return state


def run_crew(company: str, ticker: str = None) -> str:
    return run_crew_state(company, ticker)["report"]
