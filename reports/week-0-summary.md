# Week 0 Team Summary

**Week:** Dec 2–8, 2026  
**Checkpoint:** Dec 4, 2026

## Overall Progress

- Pete set up GitHub, wired the four stub agents into the orchestrator and reported six passing tests. [Pete's report](week-0-pete.md)
- Hans verified the six baseline tests, two fixture tests and ten PoC tests. His EDGAR PoC extracted JD.com's FY2025 revenue and corroborated the September 2024 Dada ownership figure across two filings. [Hans's report](week-0-hans.md)
- Phong verified all six baseline tests on Windows, documented setup, drafted the Streamlit screens, wrote the proposal outline and prepared three Week 1 issue drafts. He also started Week 1 early by wiring the local Streamlit form to the analyzer and adding a cited JD.com sample. [Phong's report](week-0-phong.md)

## On Track

- All three members reported that the baseline skeleton ran. The Week 1 target is to connect the JD.com EDGAR collector to the Research stage and display the resulting report through the Streamlit form.

## Behind or Pending

- Phong's Streamlit flow is available locally. Team-wide Streamlit launch and live data integration are pending.
- The proposed evidence schema is awaiting Pete's approval.
- The Week 1 issues are drafted locally and still need team agreement and publication. [Draft issues](../docs/week-1-issues.md)

## Key Decisions

- The team moved from school GitLab to GitHub, with active work on `dev`.
- The Week 1 demo uses JD.com and SEC EDGAR after Hans found that HKEXnews terms prohibit the planned automated collection.

## Next Week Priorities

- **Pete:** Review the proposed evidence schema and wire CrewAI and the initial agent logic.
- **Hans:** Integrate the EDGAR collector, HTML extractor and cache after schema approval.
- **Phong:** Verify the Streamlit report with the integrated pipeline and confirm that Pete and Hans can launch the app.
