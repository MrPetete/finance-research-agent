# Week 1 issue drafts

Target: December 15, 2026.

## Wire CrewAI into the analysis pipeline

Proposed owner: Pete

- Connect the four agent stages behind `src.orchestrator.analyze(company)`.
- Implement the initial Research and Verification logic with the data interfaces agreed with Hans.
- Review Hans's proposed evidence fields and agree on source and extraction metadata before integration.
- Verify that the JD.com lookup produces a Markdown report. Label sample evidence used in the demo.

## Integrate the JD.com EDGAR collector and HTML extractor

Proposed owner: Hans

- Connect the EDGAR collector and HTML extractor from [PR #2](https://github.com/MrPetete/finance-research-agent/pull/2) to the Research Agent once Pete confirms the evidence schema.
- Verify the JD FY2025 test and add a local response cache.
- Preserve source IDs, origin IDs, filing dates, periods and currencies.

## Connect the Streamlit company form to the analysis pipeline

Proposed owner: Phong

- Add `app/streamlit_app.py` with a company name or ticker field.
- Call `src.orchestrator.analyze(company)` and render the returned Markdown below the form.
- Verify the labeled JD.com sample and its EDGAR citation. Use the [mockup](streamlit-mockup.md) for the Week 2 comparison.
