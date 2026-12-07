# Week 0 Report - Pete

**Week:** Dec 2-8, 2026
**Role:** Agent Developer

## What I Completed

- Set up GitHub repo (main + dev branches)
- Designed 4-agent architecture: Research → Verification → Risk → Report
- Created full project skeleton with TDD:
  - `src/config.py` — loads API keys and model names from `.env`
  - `src/agents/research_agent.py` — `run_research(company) → dict`
  - `src/agents/verification_agent.py` — `run_verification(data) → dict`
  - `src/agents/risk_agent.py` — `run_risk_analysis(data) → dict`
  - `src/agents/report_agent.py` — `generate_report(data) → str`
  - `src/orchestrator.py` — wires all 4 agents in sequence
  - 6 tests, all green (`py -m pytest -v`)
- Added `requirements.txt`, `.env.example`, `conftest.py`
- Added `reports/` folder with weekly report template for the team

## Blockers/Issues

- None

## Changes from Plan

- TDD was applied from day one (this was a decision we made — builds good habits for Weeks 1-2)
- Switched from school GitLab to GitHub (Phong couldn't access GitLab)

## Notes

The agents are stubs only — they return empty/minimal data. Real logic starts Week 1:
- **Pete (Week 1):** wire CrewAI properly, implement Research + Verification agent logic
- **Hans (Week 1):** implement HKEx scraper + PDF extractor inside `run_research()`
- **Phong (Week 1):** build Streamlit UI on top of `analyze()` from `src/orchestrator.py`

**To get started:**
```bash
git clone git@github.com:MrPetete/finance-research-agent.git
cd finance-research-agent
git checkout dev
pip install pytest python-dotenv
py -m pytest   # should show 6 passed
```

---

**Next week focus:** Implement Research Agent with real HKEx scraping and add CrewAI wiring
