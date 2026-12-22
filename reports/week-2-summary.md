# Week 2 Team Summary

**Week:** December 16–22, 2026
**Status:** December 22 checkpoint, GitHub `dev` updated through `332ef5b`

## Update 2026-12-22

- GitHub `dev` now includes Hans's H1 ownership collector, cache, per-source provenance and regression suite. The local Week 2 checkpoint was merged and pushed as `332ef5b`.
- The offline suite passes 338 tests, with 3 integration tests deselected. A missing transaction date now renders as `date unavailable`.
- Live SEC validation and the planned three-company run remain blocked by missing `SEC_UA` on this machine. The application still has a real collector only for JD.com.

## Completed

- GitHub changes on `dev` add rule-based contradiction detection, distinct-source checks, transaction grouping, risk levels and cited report output. [PR #10](https://github.com/MrPetete/finance-research-agent/pull/10) · [PR #11](https://github.com/MrPetete/finance-research-agent/pull/11) · [PR #12](https://github.com/MrPetete/finance-research-agent/pull/12)
- Phong added the Streamlit comparison, risk display and proposal sections for slides 5–10. [Phong's report](week-2-phong.md)
- The offline checks verify flags, source links and risk presentation with synthetic evidence. The JD.com historical sample is available separately in the app.

## Open before feature freeze

- Validate the live JD.com lookup with a configured SEC contact and confirm replay from its populated cache.
- Confirm the planned three-company run and test a comparison with independent live sources. The current application routes only JD.com to a real collector.
- Update the team summary when Pete's and Hans's reports are available. Source reliability scoring, semantic search and team end-to-end runs still need confirmation.

## Week 3 priorities

- Prepare the demo and proposal using the verified citation and comparison workflows.
- Measure contradiction detection and research time on a documented evaluation set before reporting results.
