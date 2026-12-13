# Week 1 issue drafts

Target: December 15, 2026.

## December 13 checkpoint

The [team checkpoint](../reports/week-1-summary.md) records the Hans handoff and local test results. Cache PR #7 and report fix `8e41028` are integrated. The report now includes filing citations and live/cache provenance, and its prototype risk rating is hidden when evidence is unusable. The current checkout passes 98 offline tests, including Streamlit and the cache suite. The primary-laptop live/cache/browser confirmation is still pending. The three sections below remain issue drafts.

## Wire CrewAI into the analysis pipeline

Proposed owner: Pete

- Connect the four agent stages behind `src.orchestrator.analyze(company)`.
- Implement the initial Research and Verification logic with the data interfaces agreed with Hans.
- Evidence schema merged in [PR #5](https://github.com/MrPetete/finance-research-agent/pull/5). CrewAI is available as a separate entry point on `dev`.
- Run the CrewAI integration test with configured LLM and SEC access. Verify that the JD.com report includes filing evidence.

## Integrate the JD.com EDGAR collector and HTML extractor

Proposed owner: Hans

- The Research Agent calls the XBRL collector for JD.com FY2024. The HTML extractor remains available as a standalone utility.
- Run the live JD.com FY2024 and FY2025 tests. Review and integrate the file cache from [PR #7](https://github.com/MrPetete/finance-research-agent/pull/7).
- Preserve source IDs, origin IDs, filing dates, periods and currencies through the cache.

## Connect the Streamlit company form to the analysis pipeline

Proposed owner: Phong

- The company form calls `src.orchestrator.analyze(company)`. The report displays the period, currency, figure and citation for JD.com FY2024.
- Confirm the live JD.com report on a configured machine and the FY2025 sample on both teammates' machines.
- Use the [mockup](streamlit-mockup.md) for the Week 2 comparison.
