# Week 1 team checkpoint

**Period** December 9–15, 2026 · **Checkpoint** December 13, 2026
**Status** Local report fix is integrated with current `dev` and the offline suite passes. Primary-laptop live/cache/browser confirmation remains pending.

## Team progress

| Owner | Progress and evidence | Remaining work |
|---|---|---|
| Pete | His saved Week 1 report describes four CrewAI stages and a successful paid end-to-end run with live SEC evidence. Hans's newer report records cache integration and fixes through `2e22c47`. | Confirm the primary laptop using its own clean integrated checkout, cache refresh, disconnected terminal replay and actual browser Analyze action. |
| Hans | His December 12 report records merged evidence-schema and cache PRs, 87 passing offline tests including Streamlit, and a successful disconnected JD Analyze demo. | Backup ready according to his report. Retain that laptop's own local cache. |
| Phong | The report and UI changes are integrated with current `dev`. The proposal Problem section is drafted. Report regression tests and real-form AppTest cover the three supported aliases. The report includes filing citations and live/cache provenance, and omits its prototype risk rating when evidence is unusable. | Run the live refresh and disconnected terminal/browser checks on Pete's primary laptop, then confirm Pete primary and Hans backup. |

The local checkout was fast-forwarded from `ac91465` through current `origin/dev` commit `8e41028`, then the report/UI changes were integrated and pushed as `a2b07f5`. On this Windows machine, Python 3.12.16, Streamlit 1.68.0 and pytest 9.2.0 ran **98 tests successfully, with 3 integration tests deselected**. The run includes the cache suite and three Streamlit alias cases. Hans's 87-test result belongs to his integrated checkout. Each result describes its own run.

## Decisions recorded in the handoff

- Week 1 uses JD.com SEC EDGAR XBRL. Hans reports that Pete accepted this scope. The standalone HTML extractor awaits a second-source decision.
- Present `JD` through **Analyze**. The static FY2025 sample has a separate reporting period.
- The demo reference is FY2024 ending `2024-12-31`, revenue **CNY 1,158,819,000,000**, accession `0001193125-26-157870`. The figure appears as a comparison in the FY2025 Form 20-F, filed April 16, 2026. [SEC filing](https://www.sec.gov/Archives/edgar/data/1549802/000119312526157870/0001193125-26-157870-index.htm)
- Each laptop fetches independently and preserves its own retrieval timestamp during replay. Compare fiscal period, value, unit and accession across laptops.
- Risk scoring and contradiction detection remain Week 2 work. The current low rating is a prototype placeholder. Empty or unusable evidence now suppresses it in the local report.

## Remaining Week 1 checks

- [x] Retrieve current `dev` and integrate the existing local edits without losing work. The local branch incorporated `origin/dev` through `8e41028`, including the cache and report fixes.
- [ ] On Pete's intended primary laptop, run the full offline suite including Streamlit and record revision, local changes, versions, counts and exit code. This checkout's 98-test result is recorded above, but does not confirm Pete's laptop.
- [ ] Configure that laptop's own valid SEC contact, refresh JD evidence, then replay in a new process with networking blocked and `SEC_UA` absent. Compare value, period, unit, accession, real content class, extraction error and original timestamp.
- [ ] Test the actual browser Analyze action while disconnected for `JD`, `jd.com` and `JD.com, Inc.`. Check cached provenance and the original retrieval time.
- [ ] Confirm Pete primary and Hans backup after the primary checks pass. Hans remains the reported backup-ready laptop.
- [ ] Publish the three issue drafts after checking their current scope against the integrated implementation.
- [ ] Update this checkpoint with observed integration/demo results before closing Week 1.

This machine has no usable `SEC_UA` and no saved JD cache entry. Live SEC refresh, disconnected replay, actual-browser cache demo and the paid CrewAI integration were not run. Pete's primary-device checks remain pending. The offline test run does not substitute for those checks.

## Week 2 priorities from the handoff

Choose a second independent source, implement verification and risk logic, add the side-by-side evidence view, and decide cache expiry and limited transient-network retries.

## Sources reviewed

- Desktop `week-1-hans-demo-test.md`, dated December 12.
- Desktop `W1-JD-demo-comparison.md`, with Hans ready and Pete pending.
- Pete's Week 1 report in the local vault, describing the earlier 30-test run.
- [Phong's report](week-1-phong.md), local source code and the December 12 test run.
