# Week 1 Report - Phong

**Week:** Dec 9–15, 2026 · **Role:** Product Lead · **Checkpoint:** Dec 10, 2026

## What I Completed

- I updated the Streamlit report to show the JD.com revenue collected by the Research stage with its fiscal year, currency, filing date and EDGAR link.
- I verified the company form, the cited historical sample, and the prompt to configure SEC access. All 36 offline tests passed and the local Streamlit server returned HTTP 200.
- I drafted the proposal’s [Problem section](../docs/proposal-outline.md#problem) for slides 2–4 using JD.com’s two reporting periods.
- I checked GitHub and updated the [Week 1 issue drafts](../docs/week-1-issues.md) to reflect the merged evidence schema and the open file-cache PR.

## Blockers/Issues

- The live EDGAR tests require a real contact in `SEC_UA`. The separate CrewAI test also requires LLM configuration.
- I still need Streamlit confirmation from Pete and Hans. Pete shared his Week 1 report and reported 30 passing tests, including live SEC EDGAR and CrewAI, with the Streamlit tests excluded. The team summary is waiting for Hans's report.
- GitHub did not show any published issues on December 10.

## Changes from Plan

- The Week 1 demo uses JD.com and SEC EDGAR. Analyze uses FY2024 from the collector, and the offline sample shows FY2025.

---

**Next week focus:** Add the side-by-side evidence view once two independently sourced figures are available.

## December 12 checkpoint

- Reviewed Hans's Desktop Week 1 report and JD laptop-comparison checklist, together with Pete's Week 1 report saved in the local vault.
- Fixed the local report so a lookup with no usable filing evidence shows "No evidence found" and omits the prototype risk rating. Extraction errors also exclude a data point from the report.
- Tested the real Streamlit form through AppTest for `JD`, `jd.com` and `JD.com, Inc.` with the collector replaced by a fixture. Also verified the unsupported `JD.com, Inc` spelling shows no evidence and no rating.
- Local offline suite now passes **43 tests, 3 deselected**, including Streamlit. This checkout is still `ac91465` plus local edits. These counts cover the older local revision and the reporting fix.
- GitHub fetch failed with TLS/connection errors. The integrated `2e22c47` object and cache implementation are unavailable locally. Primary-device confirmation remains pending.
- Local configuration checks found no usable SEC contact and incomplete LLM configuration. Live SEC, offline cache replay and paid CrewAI integration were not run during this checkpoint.
- Prepared the [Week 1 team checkpoint](week-1-summary.md) with reported teammate results and the remaining demo checks.

## December 13 checkpoint

- Integrated the local report/UI changes with current `dev`, including the EDGAR cache and live/cache provenance from `origin/dev` through `8e41028`.
- The report shows the cited figure, fiscal period, filing details and retrieval time. It omits the prototype risk rating when no usable cited evidence exists.
- The local offline suite passes **98 tests, 3 integration tests deselected**. This Windows environment uses Python 3.12.16, Streamlit 1.68.0 and pytest 9.2.0.
- Pushed the integrated changes as `a2b07f5` to `origin/dev`.
- This machine has no usable `SEC_UA` and no saved JD cache. Pete's primary-laptop live refresh, disconnected replay and browser Analyze checks remain pending. The paid CrewAI integration was not run.
- The three issue drafts in `docs/week-1-issues.md` remain unpublished.
