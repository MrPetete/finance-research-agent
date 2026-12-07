# Week 0 Report - Phong

**Week:** Dec 2-8, 2026  
**Role:** Product Lead

## What I Completed

- I cloned the GitHub `dev` branch at `2da280ef`, set up a Python 3.12.16 virtual environment on Windows, installed the project dependencies and created a local `.env` from the example. I ran the baseline suite and confirmed all six tests passed.
- I updated the [README](../README.md#setup) with the Windows setup, test and Streamlit launch commands.
- I drafted the [Streamlit mockup](../docs/streamlit-mockup.md) for the company search and report views, including where users can check a figure's source.
- I wrote a [16-slide proposal outline](../docs/proposal-outline.md) covering the manual cross-checking problem, the agent workflow and the cited JD.com demo.
- I prepared [three Week 1 issue drafts](../docs/week-1-issues.md) covering Pete's agent integration, Hans's data collector and my Streamlit work.

## Blockers/Issues

- I could not access the school GitLab. The team moved development to GitHub.
- I verified Streamlit locally. Pete and Hans still need to confirm it runs on their machines.
- Live report verification depends on Pete reviewing Hans's evidence schema and the collector being connected. The Week 1 issues are still local drafts.

## Changes from Plan

- I used pytest to verify the Week 0 baseline before the Streamlit entry point was available.
- After reviewing Hans's findings on HKEXnews, I updated the demo materials from Tencent to JD.com so the Week 1 sample could cite an SEC EDGAR filing.

## Notes

Baseline check on Windows at the December 4 checkpoint:

```powershell
.\venv\Scripts\python.exe -m pytest -q
# 6 passed on the Week 0 skeleton
```

I started the Week 1 prototype early. The form calls `src.orchestrator.analyze(company)` and includes a separate JD.com sample with a Form 20-F citation. With the Streamlit test added, the local suite passed all seven tests. I also verified both report paths in Edge at desktop and phone widths.

---

**Next week focus:** Verify the Streamlit report with the integrated EDGAR pipeline and confirm that Pete and Hans can launch the app.
