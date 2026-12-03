# Week 0 — Project Skeleton Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create the full project folder structure with 4 CrewAI agent stubs, each covered by one failing-then-passing test, ready for Hans and Phong to clone and build on.

**Architecture:** Four agents (Research, Verification, Risk, Report) each live in their own file under `src/agents/`. Each exposes a single public function. `src/orchestrator.py` wires them together via CrewAI. Tests live under `tests/agents/` mirroring the source tree.

**Tech Stack:** Python 3.10+, CrewAI, pytest, python-dotenv

**Spec:** `D:\Huy\HackathonProject\ROADMAP.md` + `TEAM_GUIDE.md` (agent dev role)

---

## Global Constraints

- Python 3.10+ (use `py` or `python` as available on the machine)
- All source code under `src/`; all tests under `tests/`
- Branch: `dev` — never commit to `main` directly
- Commit message format: `feat:`, `test:`, `chore:` prefix
- No implementation logic yet — stubs only; real logic starts Week 1
- Each agent stub must be importable without an API key (no LLM calls at import time)
- `pytest` must run from the project root with no extra flags

---

## Review Focus

- Import without `.env` present — agents must not crash at import time
- `CrewAI` version pinning — unpinned installs can break between days
- Circular imports — `orchestrator` imports agents; agents must not import orchestrator
- pytest discovery — `tests/` needs `__init__.py` or `conftest.py` to be found
- `.env.example` completeness — missing keys will block teammates on first run

---

## File Map

| File | Purpose |
|------|---------|
| `src/__init__.py` | marks src as a package |
| `src/config.py` | loads `.env`, exposes constants |
| `src/agents/__init__.py` | package marker |
| `src/agents/research_agent.py` | stub: `run_research(company: str) -> dict` |
| `src/agents/verification_agent.py` | stub: `run_verification(data: dict) -> dict` |
| `src/agents/risk_agent.py` | stub: `run_risk_analysis(data: dict) -> dict` |
| `src/agents/report_agent.py` | stub: `generate_report(data: dict) -> str` |
| `src/orchestrator.py` | wires 4 agents in sequence via CrewAI |
| `tests/__init__.py` | package marker |
| `tests/agents/__init__.py` | package marker |
| `tests/agents/test_research.py` | one failing→passing test |
| `tests/agents/test_verification.py` | one failing→passing test |
| `tests/agents/test_risk.py` | one failing→passing test |
| `tests/agents/test_report.py` | one failing→passing test |
| `requirements.txt` | pinned dependencies |
| `.env.example` | all required keys with placeholders |
| `conftest.py` | pytest root config |

---

## Task 1: Project scaffold + config

**Files:**
- Create: `src/__init__.py`
- Create: `src/config.py`
- Create: `conftest.py`
- Create: `tests/__init__.py`
- Create: `tests/agents/__init__.py`
- Create: `requirements.txt`
- Create: `.env.example`

**Interfaces:**
- Produces: `from src.config import settings` → object with `.openrouter_api_key: str`, `.model_fast: str`, `.model_smart: str`

- [ ] **Step 1: Write failing test for config**

```python
# tests/test_config.py
def test_config_loads_model_names():
    from src.config import settings
    assert isinstance(settings.model_fast, str)
    assert len(settings.model_fast) > 0
```

- [ ] **Step 2: Run test — confirm it fails**

```bash
cd D:\Huy\HackathonProject
py -m pytest tests/test_config.py -v
```
Expected: `ModuleNotFoundError: No module named 'src'`

- [ ] **Step 3: Create scaffold files**

Create these empty files first:
- `src/__init__.py` (empty)
- `tests/__init__.py` (empty)
- `tests/agents/__init__.py` (empty)

Create `conftest.py` at project root:
```python
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
```

Create `src/config.py`:
```python
from dataclasses import dataclass
from dotenv import load_dotenv
import os

load_dotenv()

@dataclass
class Settings:
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "")
    model_fast: str = os.getenv("MODEL_FAST", "deepseek/deepseek-r1-distill-llama-70b")
    model_smart: str = os.getenv("MODEL_SMART", "anthropic/claude-opus-4-5")

settings = Settings()
```

Create `.env.example`:
```
OPENROUTER_API_KEY=your_key_here
MODEL_FAST=deepseek/deepseek-r1-distill-llama-70b
MODEL_SMART=anthropic/claude-opus-4-5
```

Create `requirements.txt`:
```
crewai>=0.76.0
python-dotenv>=1.0.0
pytest>=8.0.0
streamlit>=1.40.0
pymupdf>=1.24.0
playwright>=1.48.0
chromadb>=0.5.0
```

- [ ] **Step 4: Run test — confirm it passes**

```bash
py -m pytest tests/test_config.py -v
```
Expected: `PASSED`

- [ ] **Step 5: Commit**

```bash
git add src/__init__.py src/config.py conftest.py tests/__init__.py tests/agents/__init__.py tests/test_config.py requirements.txt .env.example
git commit -m "chore: project scaffold + config with test"
```

---

## Task 2: Research Agent stub

**Files:**
- Create: `src/agents/__init__.py`
- Create: `src/agents/research_agent.py`
- Create: `tests/agents/test_research.py`

**Interfaces:**
- Produces: `run_research(company: str) -> dict` with keys `company`, `sources`, `raw_data`

- [ ] **Step 1: Write failing test**

```python
# tests/agents/test_research.py
from src.agents.research_agent import run_research

def test_run_research_returns_expected_shape():
    result = run_research("Test Corp")
    assert result["company"] == "Test Corp"
    assert "sources" in result
    assert "raw_data" in result
```

- [ ] **Step 2: Run test — confirm it fails**

```bash
py -m pytest tests/agents/test_research.py -v
```
Expected: `ModuleNotFoundError` or `ImportError`

- [ ] **Step 3: Implement stub**

Create `src/agents/__init__.py` (empty).

Create `src/agents/research_agent.py`:
```python
"""Research Agent — collects data from HKEx and annual reports."""

def run_research(company: str) -> dict:
    """Gather raw data for a company from multiple sources.
    
    Args:
        company: Company name or ticker (e.g. "Tencent" or "0700.HK")
    
    Returns:
        dict with keys: company, sources (list), raw_data (list of dicts)
    
    TODO Week 1: implement HKEx scraper + PDF extractor here.
    """
    return {
        "company": company,
        "sources": [],
        "raw_data": [],
    }
```

- [ ] **Step 4: Run test — confirm it passes**

```bash
py -m pytest tests/agents/test_research.py -v
```
Expected: `PASSED`

- [ ] **Step 5: Commit**

```bash
git add src/agents/__init__.py src/agents/research_agent.py tests/agents/test_research.py
git commit -m "feat: research agent stub with test"
```

---

## Task 3: Verification Agent stub

**Files:**
- Create: `src/agents/verification_agent.py`
- Create: `tests/agents/test_verification.py`

**Interfaces:**
- Consumes: output of `run_research()` → dict with `raw_data` list
- Produces: `run_verification(data: dict) -> dict` with keys `verified_facts`, `contradictions`

- [ ] **Step 1: Write failing test**

```python
# tests/agents/test_verification.py
from src.agents.verification_agent import run_verification

def test_run_verification_returns_expected_shape():
    sample = {"company": "Test Corp", "sources": [], "raw_data": []}
    result = run_verification(sample)
    assert "verified_facts" in result
    assert "contradictions" in result
    assert isinstance(result["contradictions"], list)
```

- [ ] **Step 2: Run test — confirm it fails**

```bash
py -m pytest tests/agents/test_verification.py -v
```
Expected: `ModuleNotFoundError`

- [ ] **Step 3: Implement stub**

Create `src/agents/verification_agent.py`:
```python
"""Verification Agent — cross-checks facts, detects contradictions."""

def run_verification(data: dict) -> dict:
    """Cross-verify collected data and flag contradictions.
    
    Args:
        data: Output from run_research()
    
    Returns:
        dict with keys: verified_facts (list), contradictions (list)
    
    TODO Week 2: implement contradiction detection algorithm here.
    """
    return {
        "verified_facts": [],
        "contradictions": [],
    }
```

- [ ] **Step 4: Run test — confirm it passes**

```bash
py -m pytest tests/agents/test_verification.py -v
```
Expected: `PASSED`

- [ ] **Step 5: Commit**

```bash
git add src/agents/verification_agent.py tests/agents/test_verification.py
git commit -m "feat: verification agent stub with test"
```

---

## Task 4: Risk Agent stub

**Files:**
- Create: `src/agents/risk_agent.py`
- Create: `tests/agents/test_risk.py`

**Interfaces:**
- Consumes: output of `run_verification()` → dict with `verified_facts`, `contradictions`
- Produces: `run_risk_analysis(data: dict) -> dict` with keys `risk_level`, `flags`

- [ ] **Step 1: Write failing test**

```python
# tests/agents/test_risk.py
from src.agents.risk_agent import run_risk_analysis

def test_run_risk_analysis_returns_expected_shape():
    sample = {"verified_facts": [], "contradictions": []}
    result = run_risk_analysis(sample)
    assert result["risk_level"] in ("low", "medium", "high")
    assert "flags" in result
    assert isinstance(result["flags"], list)
```

- [ ] **Step 2: Run test — confirm it fails**

```bash
py -m pytest tests/agents/test_risk.py -v
```
Expected: `ModuleNotFoundError`

- [ ] **Step 3: Implement stub**

Create `src/agents/risk_agent.py`:
```python
"""Risk Agent — classifies financial, regulatory, and market risks."""

def run_risk_analysis(data: dict) -> dict:
    """Analyze risks from verified data.
    
    Args:
        data: Output from run_verification()
    
    Returns:
        dict with keys: risk_level ("low"/"medium"/"high"), flags (list of dicts)
    
    TODO Week 2: implement risk classification rules here.
    """
    return {
        "risk_level": "low",
        "flags": [],
    }
```

- [ ] **Step 4: Run test — confirm it passes**

```bash
py -m pytest tests/agents/test_risk.py -v
```
Expected: `PASSED`

- [ ] **Step 5: Commit**

```bash
git add src/agents/risk_agent.py tests/agents/test_risk.py
git commit -m "feat: risk agent stub with test"
```

---

## Task 5: Report Agent stub

**Files:**
- Create: `src/agents/report_agent.py`
- Create: `tests/agents/test_report.py`

**Interfaces:**
- Consumes: output of `run_risk_analysis()` → dict with `risk_level`, `flags`
- Produces: `generate_report(data: dict) -> str` — non-empty markdown string

- [ ] **Step 1: Write failing test**

```python
# tests/agents/test_report.py
from src.agents.report_agent import generate_report

def test_generate_report_returns_non_empty_string():
    sample = {"company": "Test Corp", "risk_level": "low", "flags": [], 
              "verified_facts": [], "contradictions": []}
    result = generate_report(sample)
    assert isinstance(result, str)
    assert len(result) > 0
    assert "Test Corp" in result
```

- [ ] **Step 2: Run test — confirm it fails**

```bash
py -m pytest tests/agents/test_report.py -v
```
Expected: `ModuleNotFoundError`

- [ ] **Step 3: Implement stub**

Create `src/agents/report_agent.py`:
```python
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
```

- [ ] **Step 4: Run test — confirm it passes**

```bash
py -m pytest tests/agents/test_report.py -v
```
Expected: `PASSED`

- [ ] **Step 5: Commit**

```bash
git add src/agents/report_agent.py tests/agents/test_report.py
git commit -m "feat: report agent stub with test"
```

---

## Task 6: Orchestrator + full suite run

**Files:**
- Create: `src/orchestrator.py`

**Interfaces:**
- Produces: `analyze(company: str) -> str` — calls all 4 agents in sequence, returns report string

- [ ] **Step 1: Write failing test**

```python
# tests/test_orchestrator.py
from src.orchestrator import analyze

def test_analyze_returns_report_string():
    result = analyze("Test Corp")
    assert isinstance(result, str)
    assert "Test Corp" in result
```

- [ ] **Step 2: Run test — confirm it fails**

```bash
py -m pytest tests/test_orchestrator.py -v
```
Expected: `ModuleNotFoundError`

- [ ] **Step 3: Implement orchestrator**

Create `src/orchestrator.py`:
```python
"""Orchestrator — wires all 4 agents in sequence."""

from src.agents.research_agent import run_research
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
    research = run_research(company)
    verified = run_verification(research)
    risks = run_risk_analysis(verified)
    report_data = {**research, **verified, **risks}
    return generate_report(report_data)
```

- [ ] **Step 4: Run full test suite**

```bash
py -m pytest -v
```
Expected: **all 6 tests PASS**, zero failures

- [ ] **Step 5: Commit + push to dev**

```bash
git add src/orchestrator.py tests/test_orchestrator.py
git commit -m "feat: orchestrator wiring all 4 agents with test"
git push origin dev
```

---

## Done When

- [ ] `py -m pytest -v` shows 6 green tests from project root
- [ ] All files committed to `dev` branch on GitHub
- [ ] Hans and Phong can clone + run `py -m pytest` without errors
