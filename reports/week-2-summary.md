# Week 2 Team Summary

- **Week:** December 16-22, 2026
- **Checkpoint:** December 23, 2026 (offline replay corrected December 28)
- **Status:** The rule-based JD.com prototype works offline with both caches populated. JD.com remains the only confirmed live lookup.

## Overall progress

- Pete completed the verification, risk, report, and orchestration stages. The pipeline now groups equivalent transactions, compares metrics with metric-specific tolerances, protects against same-filing self-comparison, reports contradictions with citations, and suppresses risk ratings when comparison evidence is absent. His H1 integration also added per-source provenance, metric labels, coverage warnings, and shared provenance output. [Pete's report](week-2-pete.md)
- Hans completed the ownership extractor and cache work. The Windows replay returned JD.com's 63.2% Dada stake from both the JD.com Form 20-F and Dada Form 6-K, alongside JD.com's FY2024 revenue. Fresh retrieval, cache hit, and offline replay returned the same evidence. [Ownership collector and cache PR](https://github.com/MrPetete/finance-research-agent/pull/13)
- Phong completed the side-by-side Streamlit comparison, risk display, and proposal Solution and Architecture sections for slides 5-10. Synthetic Streamlit tests cover comparison, risk presentation, and transaction grouping. [Phong's report](week-2-phong.md)
- The merged offline suite reached 338 passing tests, with 3 live integration tests deselected. The final `dev` checkpoint referenced by the reports is `8ee4324` and the Week 2 work also includes PRs #10-#14.

## On track

- Rule-based contradiction detection and risk calculation are implemented and covered by unit and fixture tests.
- The report distinguishes Revenue and Ownership when the same publisher appears more than once, preserves source links, and shows provenance and coverage warnings.
- The JD.com Analyze path returns FY2024 revenue of CNY 1,158,819,000,000 from one source and matching 63.2% ownership claims from JD.com's 20-F and Dada's 6-K. The two issuers filed on SEC EDGAR. Pete confirmed all three citations in a December 28 Streamlit Analyze test with external connections blocked after populating both the EDGAR and ownership caches.
- The Streamlit comparison view and proposal material are ready for Week 3 demo and presentation work.

## Behind or pending

- Populate `data/cache/edgar` and `data/cache/ownership` on the recording laptop and rehearse Analyze with `EDGAR_CACHE_MODE=offline`. Refreshing from SEC needs a valid `SEC_UA`.
- Only JD.com routes to a real collector. The planned three-company run and an independent-source contradiction case remain open.
- LLM verification was deferred. The timed live CrewAI check carried over to Week 3. [Pete's Week 3 results](https://github.com/MrPetete/finance-research-agent/blob/e189082140198357b80975b21fc2c3d3bb8c14de/reports/week-3-pete.md)
- Source reliability scoring, semantic search, and the evaluation dataset remain Week 3 work.

## Key decisions

- Use metric-specific tolerance. Ownership uses 0.5 percentage points and other metrics use 10%.
- Group records by `transaction_id` when equivalent events have different date precision, such as `2024-09` and `2024-09-16`.
- Compare distinct origins only and preserve each source's value, period, citation, and retrieval provenance.
- Suppress the risk rating when no comparable evidence exists.
- Use both caches for offline Analyze. The historical sample is a separate path.

## Week 3 priorities

- Rehearse the offline JD.com demo on the recording laptop with both caches.
- Add two more company lookups and an independent source.
- Add a contradiction case to the evaluation set and measure precision, recall, F1, and end-to-end timing.
- Record the demo and complete the proposal using the verified comparison and citation workflow.

## Sources

- Hans's Week 2 report (team copy in `Desktop/WEEK 2`), with [ownership collector and cache PR #13](https://github.com/MrPetete/finance-research-agent/pull/13)
- [Pete's revised Week 2 report](https://github.com/MrPetete/finance-research-agent/blob/e189082140198357b80975b21fc2c3d3bb8c14de/reports/week-2-pete.md)
- [Phong's Week 2 report](week-2-phong.md)
- [Team Guide](file:///C:/Users/DELL/Desktop/Hongkong%20hackathon/TEAM_GUIDE.md)
