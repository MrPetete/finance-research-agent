# Verification benchmark v1

`verification_v1.json` contains 30 labeled pairs of already-extracted observations. Each case has an `id`, primary `category`, `expected` outcome, `reason` and `input`. Pass only `input` to `src.agents.verification_agent.run_verification`. IDs and origins are local to each case. No network, credentials or local cache is required.

## Label policy

- **not_comparable** (13): no independent pair of usable observations. Ignore failed or missing values. Require distinct filing origins, the same metric and unit, and matching fiscal periods or event dates of the same type. A common transaction ID joins different date precisions; separate deals do not match. Do not assume currency or scale conversion.
- **contradiction** (7): comparable ownership stakes differ by more than 0.5 percentage points, or other nonnegative figures differ by more than 10% of the larger value. Six straightforward conflicts plus one transaction conflict (W3-29).
- **agreement** (10): comparable observations match or fall within tolerance, including equality at the cutoff. Within tolerance does not mean identical. W3-10 tests the absolute ownership cutoff from above; W3-14 tests equality.

For each pair expect one contradiction, one verified fact, or neither, respectively for contradiction, agreement and not_comparable. Treat simultaneous or multiple outputs as invalid. Score contradiction as positive and also report three-way outcomes so abstentions cannot masquerade as agreements.

## Scope and provenance

W3-28 uses the two cached SEC ownership records from [JD's 20-F](https://www.sec.gov/Archives/edgar/data/1549802/000119312525083473/d871796d20f.htm) and [Dada's 6-K](https://www.sec.gov/Archives/edgar/data/1793862/000110465924100255/tm2424104d1_6k.htm). Both report 63.2%. The input retains the source identifiers and selected fields, not full documents. All other cases use invented figures and synthetic origins. No planted discrepancy is attributed to a real issuer.

Labels were assigned by policy, not copied from predictions. This is a designed rule-coverage set, not a blind sample of filings. It does not measure retrieval, extraction, real-world error prevalence or end-to-end research time. Keep v1 fixed when comparing revisions; document any label corrections.

Run `py -m pytest -q tests/test_verification_benchmark.py` from the repository root to check dataset integrity, not model accuracy.

## Verification results · Dec 28, 2026

Run `py -m benchmarks.evaluate` from the project root. [Saved JSON](results_v1.json) includes each expected and predicted label. Python 3.13.2, verifier at `8ee4324`. Rows are expected, columns predicted.

| Expected | Contradiction | Agreement | Not comparable |
|---|---:|---:|---:|
| Contradiction | 7 | 0 | 0 |
| Agreement | 0 | 10 | 0 |
| Not comparable | 0 | 0 | 13 |

Contradiction precision 100%, recall 100%, F1 1.00. Three-way accuracy 100%. Undefined ratios are JSON null. All seven conflicts were planted. The only real pair was an agreement. These results measure rule coverage, not accuracy on unseen financial filings.

Verifier only: 0.084 ms per 30-case batch (2.81 µs per pair), median of seven runs of 100 batches after scoring. No parsing, network, UI or LLM time. Timings vary by machine.

## Research timing (separate from verifier scoring)

JD.com, Dec 28: 3 live SEC lookups (median 2.306 s, mean 2.872 s); 15 offline replays (median 1.17 ms, mean 5.15 ms). Replay preserved records, sources and timestamps. One successful live CrewAI run with fresh SEC data took 24.720 s. FY2024 revenue CNY 1,158,819,000,000; JD 20-F and Dada 6-K both 63.2%; no contradictions, low prototype risk, three filing links. All successful calls under five minutes.

[Raw timings](research_timing.json). `py -m benchmarks.time_research` times `analyze_company` through Markdown generation in-process using isolated temporary caches. It requires a configured SEC_UA and internet. Each refresh is followed by five offline replays. Timing excludes imports, waits between trials, response checks and browser rendering.

The separate CrewAI test times `run_crew_state` after import, including live model calls. With configured SEC and LLM credentials, in Git Bash run `EDGAR_CACHE_MODE=refresh CREWAI_TRACING_ENABLED=false OTEL_SDK_DISABLED=true py -m pytest -s -m integration tests/test_crew.py::test_crew_runs_end_to_end`. This can cost API credits and refresh local caches; set EDGAR_CACHE_DIR and OWNERSHIP_CACHE_DIR to disposable directories to protect demo data as in this run. The first attempt failed with HTTP 400 before removing the temperature override. The successful run is a single observation, not an average or a reliability estimate.
