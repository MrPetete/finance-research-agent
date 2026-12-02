# Finance Research Agent

AI agent system for the Hong Kong AI Agents Challenge 2027 - built to automate financial due diligence and catch contradictions across sources.

**What it does:** You type a company name, the agent scrapes Hong Kong stock exchange data, pulls annual reports, checks news, compares everything, and flags where sources disagree. Then it generates a cited report with risk levels and next steps.

**Why it matters:** Banks waste hours manually cross-checking company data. We built this to do it in minutes and catch the stuff humans miss.

---

## Competition Details

- **Challenge:** Hong Kong AI Agents Challenge 2027
- **Track:** Finance & Business - Topic 1 (Information Research and Rapid Decision-Making)
- **Team:** Pete (agent dev), Hans (data engineer), Phong (product)
- **Deadline:** January 3, 2027
- **Prize:** HK$100k grand prize + internships

---

## How It Works

```
You type: "Tencent Holdings (0700.HK)"
        ↓
Research Agent gathers:
  - HKEx announcements (last 6 months)
  - Annual reports (PDF extraction)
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
- **Data:** HKEx scraping (Playwright), PDF extraction (PyMuPDF), vector search (ChromaDB)
- **Deploy:** Docker + Render/Railway

---

## Project Structure

```
HackathonProject/
├── src/
│   ├── agents/          # 4 agents: Research, Verify, Risk, Report
│   ├── tools/           # Scraping, PDF, search
│   ├── orchestrator.py  # Main coordination
│   └── config.py
├── app/
│   └── streamlit_app.py # Web UI
├── data/
│   ├── raw/             # Downloaded docs
│   ├── processed/       # Extracted data
│   └── vectordb/        # ChromaDB
├── tests/               # Unit tests + benchmark
├── docs/                # Proposal, technical docs
├── ROADMAP.md           # Week-by-week plan
└── README.md            # You're here
```

---

## Setup

1. **Clone the repo:**
```bash
git clone http://115.25.62.37/[your-group]/finance-research-agent.git
cd finance-research-agent
```

2. **Install dependencies:**
```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

3. **Add API keys:**
```bash
cp .env.example .env
# Edit .env and add your OpenRouter API key
```

4. **Run it:**
```bash
streamlit run app/streamlit_app.py
```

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
- HKEx scraper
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

**See [ROADMAP.md](ROADMAP.md) for detailed task breakdown.**

---

## Status

- [x] Planning complete
- [x] Roles assigned
- [ ] Project structure pushed to GitLab
- [ ] Week 1 tasks started

**Last updated:** Dec 2, 2026  
**Days remaining:** 32
