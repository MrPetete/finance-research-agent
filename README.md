# Finance Research Agent

AI agent system for the Hong Kong AI Agents Challenge 2027 - built to automate financial due diligence and catch contradictions across sources.

**What we are building:** Enter a company name to get a cited report that flags conflicting figures and highlights risks. The Week 1 demo focuses on JD.com and SEC EDGAR.

**Why it matters:** Financial analysts need to check the source and reporting period of a figure before relying on it. The report aims to make those checks quicker.

---

## Competition Details

- **Challenge:** Hong Kong AI Agents Challenge 2027
- **Track:** Finance & Business - Topic 1 (Information Research and Rapid Decision-Making)
- **Team:** Pete (agent dev), Hans (data engineer), Phong (product)
- **Deadline:** January 3, 2027
- **Prize:** HK$100k grand prize + internships

---

## How It Works

Streamlit runs the four Python stages in sequence. For JD.com, the Research stage reads SEC EDGAR and the Report stage displays the figure with its filing citation. The diagram describes the planned pipeline.

```
You type: "JD.com (JD)"
        ↓
Research Agent gathers:
  - SEC EDGAR filings for supported companies
  - Annual reports (planned PDF extraction)
  - News articles
        ↓
Verification Agent compares:
  - Spots contradictions ("revenue HK$500M" vs "HK$520M")
  - Scores source reliability (official > news > PR)
        ↓
Risk Agent flags:
  - Financial risks (debt up, revenue down)
  - Regulatory issues (investigations, penalties)
  - Market signals (stock drops, lawsuits)
        ↓
Report Agent outputs:
  - Executive summary
  - Side-by-side contradiction view
  - Risk assessment (low/medium/high)
  - Actionable recommendations
```

---

## Tech Stack

- **Framework:** CrewAI (we know it, it's fast)
- **LLMs:** DeepSeek R1 Distill Llama 70B (extraction) + Claude Opus (reasoning)
- **Frontend:** Streamlit
- **Data:** SEC EDGAR is the Week 1 source for JD.com. PDF extraction and vector search are planned.
- **Deploy:** Docker + Render/Railway

---

## Project Structure

```
finance-research-agent/
├── src/
│   ├── agents/          # 4 agents: Research, Verify, Risk, Report
│   ├── tools/           # Standalone EDGAR collector and HTML extractor
│   ├── orchestrator.py  # Main coordination
│   └── config.py
├── app/
│   └── streamlit_app.py # Web UI
├── tests/               # Agent, orchestrator and UI tests
├── docs/                # Proposal, mockup and Week 1 issue drafts
├── reports/             # Weekly reports
└── README.md            # You're here
```

---

## Setup

1. **Clone the repo:**
```bash
git clone --branch dev https://github.com/MrPetete/finance-research-agent.git
cd finance-research-agent
```

2. **Install dependencies with Python 3.12:**
```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

On Windows, run these commands in PowerShell:

```powershell
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

3. **Create local configuration:**
```bash
cp .env.example .env
```

On Windows, use `Copy-Item .env.example .env` if you do not already have an `.env`. Enter your SEC contact details in `SEC_UA` for live EDGAR requests. The offline tests run without credentials.

4. **Run the offline tests:**

```bash
python -m pytest -q -m "not integration"
```

On Windows:

```powershell
.\venv\Scripts\python.exe -m pytest -q -m "not integration"
```

To check EDGAR directly, set `SEC_UA` to your app name and contact email, then run `python -m pytest -q -m integration`. These tests require network access.

5. **Run Streamlit from the repo root:**

```bash
python -m streamlit run app/streamlit_app.py
```

On Windows:

```powershell
.\venv\Scripts\python.exe -m streamlit run app/streamlit_app.py
```

**Analyze** retrieves JD.com's FY2024 revenue and filing citation when `SEC_UA` is configured. Try `JD`, `JD.com`, or `JD.com, Inc.`. The app shows an empty filing section for other companies. Risk ratings are placeholders.

In JD-only mode, **JD filing · FY2025 only** displays the cited FY2025 historical figure without calling EDGAR. **Test how conflicts are flagged** lets you adjust a fictional ownership figure without changing the filings. Download the filing report as PDF or Markdown. Streamlit uses the Python stages without an LLM key. To test the separate CrewAI entry point, configure `LLM_API_KEY`, `MODEL_FAST` and `SEC_UA`, then run `python -m pytest -q tests/test_crew.py -m integration`.

---

## Git Workflow

**Rules:**
- `main` branch is protected (can't push directly)
- Always work on `dev` branch
- Weekly merge requests: `dev` → `main`

**Daily flow:**
```bash
git checkout dev
git pull origin dev
# ... do your work ...
git add .
git commit -m "feat: your change"
git push origin dev
```

**Commit format:**
- `feat:` New feature
- `fix:` Bug fix
- `docs:` Documentation
- `test:` Tests

---

## Team Roles

**Pete (Agent Developer)**
- Build the 4-agent system (CrewAI)
- Write LLM prompts
- Contradiction detection algorithm
- Benchmark dataset + evaluation

**Hans (Data Engineer)**
  - SEC EDGAR collector
- PDF extraction pipeline
- Vector database (ChromaDB)
- Cloud deployment

**Phong (Product Lead)**
- Streamlit UI/UX
- Proposal PPT (15-20 slides)
- Demo video (3-5 minutes)
- Project management

---

## Timeline

| Week | Deadline | Goal |
|------|----------|------|
| Week 0 | Dec 8 | Project setup done |
| Week 1 | Dec 15 | End-to-end skeleton working |
| Week 2 | Dec 22 | Full prototype (core features done before exams) |
| Week 3 | Dec 29 | Demo video + proposal ready |
| Week 4 | Jan 3 | Submit |

See the [Week 0 team summary](reports/week-0-summary.md) and [Week 1 issue drafts](docs/week-1-issues.md) for the current work and handoff.

---

## Status

- [x] Planning complete
- [x] Roles assigned
- [x] Week 0 skeleton available on `dev`
- [x] Week 1 Streamlit prototype started
- [x] JD.com filing evidence connected to the report
