# Finance Research Agent: technical guide

Week 3 · December 28, 2026 · [Code snapshot b0b2224](https://github.com/MrPetete/finance-research-agent/tree/b0b2224)

The prototype answers a narrow question: **do two filings agree on JD.com’s stake in Dada after the September 2024 transaction?** It also reports JD’s FY2024 revenue. The ownership claims can be compared with each other. The revenue figure has one source and is cited, not independently verified.

## Three-company review mode (optional)

This is an offline review of an approved SEC snapshot, not live market coverage. The standard JD demo below stays available in a separate process. Do not put the private package, credentials or cache paths in Git. Obtain a trusted archive checksum and summary digest from the reviewer, verify the package and run its offline replay first. Never take these settings from a search field.

From the project root in Git Bash, set `snapshot` to the absolute extracted folder (Windows: `D:/...`) and `pin` to the trusted SHA-256 of **SEC_recheck.json**, not the ZIP. Use a separate terminal and apply these settings only to the app command:

```bash
SEC_REVIEW_DIR="${snapshot:?set snapshot}" SEC_REVIEW_SHA256="${pin:?set pin}" \
EDGAR_CACHE_DIR="$snapshot/revenue" EDGAR_CACHE_MODE=offline \
python -m streamlit run app/streamlit_app.py --server.address=127.0.0.1 --server.port=8529
```

The summary pins the directory hash and reviewed revenue observations. A failed integrity check stops the lookup; it does not fall back to JD. The separate JD ownership cache is optional. The model button still needs an explicit click and an online provider. Do not send private replay material to external services without authorization. The legacy CrewAI and research entry points have not been extended to multiple companies.

| Enter | What to check |
|---|---|
| JD or JD.com | FY2024 and FY2025 from one filing, +12.97%. With both ownership filings, one 63.2% agreement; the two revenue periods do not count as corroboration. |
| Alibaba or BABA | CNY 996,347,000,000, year ended March 31, 2025. Single filing, no risk rating. |
| Baidu or BIDU | CNY 129,079,000,000, year ended December 31, 2025. Single filing, no risk rating. |
| Apple or AAPL | Identified, analysis unsupported. No financial report. |
| Alibaba Group Holding Ltd | Multiple listings: enter BABA rather than guessing a listing. |

Missing reviewed entries can produce partial coverage or a pending status. Each submission clears the preceding report and AI plan. To return to the original demo, stop this instance and launch without the review variables. Do not export the review cache settings into live, test or benchmarking sessions.

## Run the demo

Run commands from the repository root. Examples use Git Bash on Windows. The measured environment used Python 3.13.2 and CrewAI 1.14.4. The [requirements](../requirements.txt) specify minimum versions, not an exact environment lock.

```bash
py -3.13 -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
# Keep an existing .env intact.
test -f .env || cp .env.example .env
```

For live SEC access, set `SEC_UA` in `.env` to the application name and a real contact email. Keep credentials and caches out of Git. The direct pipeline needs no LLM key.

**Before recording**, run this on the computer that will present. `auto` reuses valid entries and fetches missing ones. To replace old snapshots deliberately, use `refresh` instead. Both modes can contact the SEC.

```bash
EDGAR_CACHE_MODE=auto python -c 'from src.orchestrator import analyze_company; print(analyze_company("JD")["evidence"]["coverage"])'
```

Expect `revenue_available: True` and `ownership_usable: 2`. Next confirm that the saved evidence alone produces the complete report:

```bash
EDGAR_CACHE_MODE=offline python -c 'from src.orchestrator import analyze; print(analyze("JD"))'
EDGAR_CACHE_MODE=offline python -m streamlit run app/streamlit_app.py --server.address=127.0.0.1
```

Enter **JD** and click **Analyze**. `JD.com` and `JD.com, Inc.` also work, ignoring case and surrounding spaces. In JD-only mode, **JD filing · FY2025 only** is a separate static FY2025 example; it does not exercise research. The reviewed snapshot also supports Alibaba and Baidu revenue.

| Check | Expected in the full cached report |
|---|---|
| Revenue | CNY 1,158,819,000,000 for the year ended 2024-12-31 |
| Ownership | JD 20-F: 63.2% (September 2024); Dada 6-K: 63.2% (September 16 announcement) |
| Verification | One exact agreement, zero conflicts, low evidence disagreement risk |
| Sources | Three filing links; cached origin and original UTC retrieval time, shared if identical |

**Test how conflicts are flagged** runs W3-29 separately from the lookup, even if JD is still in the input. It reads the bundled [benchmark](../benchmarks/verification_v1.json), not the expected label, and calls the verifier and risk agent without contacting the SEC or an LLM. Move Source B from 36% to 34.5% to see the inclusive tolerance, then to 34% for an exact match. Back to report restores the previous analysis without another request.

For the recording, keep the synthetic warning visible. Point out Source A (34%) and Source B (36%): the 2 percentage point difference exceeds the 0.5 point tolerance. One comparison is flagged out of one, so disagreement risk is High. These are invented figures, not a claim about JD. Click **Analyze** with JD to return to the real agreement.

To reproduce just the verification step in a terminal:

```bash
python -c 'import json; from src.agents.verification_agent import run_verification; cases=json.load(open("benchmarks/verification_v1.json",encoding="utf-8")); c=next(c for c in cases if c["id"]=="W3-29"); print(c["id"],run_verification(c["input"]))'
```

This command tests the verifier, not the UI. It should flag 34% versus 36% for one transaction. The [Streamlit tests](../tests/test_streamlit_app.py) exercise the side-by-side display with synthetic evidence.

## How a request becomes a report

| Entry point | Execution path | Network requirements |
|---|---|---|
| [Streamlit Analyze](../app/streamlit_app.py) | `analyze_company` → comparison widgets and `generate_report` | SEC unless cached; no LLM |
| [Python API](../src/orchestrator.py) | `analyze_company` returns structured state; `analyze` returns Markdown | Same as Streamlit |
| [CrewAI](../src/crew.py) | Four sequential agents call tools for collection, verification, risk and reporting. `run_crew_state` returns shared state; `run_crew` returns its report. | Live LLM even when SEC mode is offline |

The CrewAI tools pass structured data through a shared dictionary. The verification rules run in Python. The returned report comes from the report tool’s stored Markdown, not a model rewrite. The LLM orchestrates tool use; it does not adjudicate the numbers.

### Optional AI Research Insights

After **Analyze**, scroll below the report and choose **Generate AI Research Insights**. This sends a separate online request even when `EDGAR_CACHE_MODE=offline`. Configure `LLM_API_KEY`, an Anthropic-compatible `LLM_BASE_URL` and `MODEL_SMART` (falls back to `MODEL_FAST`). Do not expose a server-funded model button to anonymous users without access and spending controls.

The [insights module](../src/agents/insights.py) sends selected public figures, dates, source IDs, assessment text and allowed checks, not full filings, raw excerpts or the search input. The model chooses and ranks a check for each evidence group. Python supplies the executive summary, uncertainties, wording and source references. IDs correspond to the report’s filing links. This is prioritization, not independent verification or investment advice.

Unknown or mismatched citations, extra claims and incomplete plans are rejected. A failed request leaves the report available. Results stay in the current session until a new lookup or the static filing replaces them. The sample and synthetic example never invoke the model.

### Evidence and provenance

[Research](../src/agents/research_agent.py) returns `(result, meta)` through `run_research_with_meta`. `result` holds `company`, `sources` and `raw_data`. Join each observation to its citation by `source_id`, not publisher name or list position. `run_research` returns only `result`.

| ID | Filing | Use |
|---|---|---|
| `S01` | [JD 20-F filed April 2026](https://www.sec.gov/Archives/edgar/data/1549802/000119312526157870/d53690d20f.htm) | XBRL comparative revenue for FY2024, not the filing year |
| `html:0001193125-25-083473` | [JD 20-F filed April 2025](https://www.sec.gov/Archives/edgar/data/1549802/000119312525083473/d871796d20f.htm) | September ownership observation |
| `html:0001104659-24-100255` | [Dada 6-K filed September 2024](https://www.sec.gov/Archives/edgar/data/1793862/000110465924100255/tm2424104d1_6k.htm) | Announcement of the same transaction |

These are three filings on **one platform**, SEC EDGAR. Two issuers supply the comparable ownership claims. The 6-K announcement label describes this filing; it is not a general interpretation of all 6-K dates.

The orchestrator exposes `meta` as `state['evidence']`. `by_source` maps usable source IDs to `origin` and `retrieved_at_utc`. Retrieval time is distinct from fiscal year end, transaction date and filing date. [Reporting](../src/agents/report_agent.py) prints shared provenance once, or separate rows when origins or timestamps differ. Repeated publishers trigger metric labels.

### Annual revenue change

When the collector supplies two comparable annual observations, the report orders them by `raw_data.fiscal_year_end` and checks the fiscal starts, issuer CIK, units, scale, XBRL tag and source references. It calculates `(current − prior) / prior` from raw values and rounds the percentage only for display. The filing date and filing-level `reporting_period_end` cannot identify the year of a comparative column. A shared filing is not independent corroboration. The trend does not affect disagreement risk.

The [synthetic report tests](../tests/agents/test_revenue_change.py) use Hans’s W3 fixtures only. JD gives +12.97% from FY2024 to FY2025. The FY2025-only, Alibaba and Baidu examples keep their available dates and citations but omit the rate. The calculation requires exactly two consecutive full calendar-length fiscal years and a positive baseline. Short periods and 52/53-week calendars are not supported. A single-year live lookup does not borrow data from the historical sample.

### Comparison and risk

1. [Verification](../src/agents/verification_agent.py) skips failed extractions and missing values. Duplicate source IDs in the source registry are rejected. A group needs at least two distinct origins (`origin_id`, falling back to `source_id`).
2. Match metric and unit plus either a shared `transaction_id` or the same period type and date. The transaction key lets month-level and day-level observations describe the same event without inventing a precise date. No automatic FX or scale conversion occurs.
3. For percentage ownership, flag a spread **greater than 0.5 percentage points**. For other supported positive amounts, flag `(max − min) / max > 0.10`. Equality at either cutoff is within tolerance. A zero maximum skips the relative comparison. Negative amounts are outside the benchmark’s scope.
4. Return `verified_facts` and `contradictions` with original values and IDs. Agreement means within tolerance, not necessarily identical or true. A conflict retains the triggering rule and a synthetic marker where applicable.
5. [Risk](../src/agents/risk_agent.py) divides flagged groups by all comparable groups. Low is at most 0.33, medium is above 0.33 through 0.66, and high is above 0.66. This measures disagreement, not investment risk or source credibility. With no comparisons the internal default is low, but the UI and evidence-aware report suppress the rating.

### Recommended follow-up actions

The Markdown report and the W3-29 example use the same Python rules. A conflict prompts reconciliation before either figure is used. For ownership, check the effective date and share count. An exact JD match prompts citation of both filings, while a near match asks the analyst to retain both values and check rounding. A single revenue filing calls for a second source for the same period and currency. Missing data prompts retrieval, and cached observations prompt a check for amendments. An unsupported lookup gets no invented findings.

These are research steps, not trading advice. They do not change the risk score, fetch new data or require an extra model call.

### Cache and failure behavior

`EDGAR_CACHE_MODE` controls both [revenue](../src/tools/edgar_cache.py) (`data/cache/edgar`, override `EDGAR_CACHE_DIR`) and [ownership](../src/tools/ownership_cache.py) (`data/cache/ownership`, override `OWNERSHIP_CACHE_DIR`). `offline` never fetches missing SEC data. A valid cache can be old; show its timestamp. The ownership cache requires a valid complete pair before writing.

| Symptom | Check first |
|---|---|
| Revenue only | Check the ownership cache separately. Refresh online with a valid SEC contact, then repeat the offline check. |
| One ownership filing | Verification is incomplete. Do not present a match or conflict for this pair. |
| Ownership but no revenue | Keep the ownership comparison; check the revenue cache and SEC connectivity. |
| No evidence | Check the company alias, working directory, cache overrides and `SEC_UA`. A missing collector does not establish low risk. |
| CrewAI HTTP 400 about temperature | Use the corrected snapshot. The configured model rejected an explicit `temperature=0`; the wrapper now leaves it unset. |

## Reproduce the checks

```bash
python -m pytest -q -m 'not integration' -p no:cacheprovider
python -m benchmarks.evaluate
```

The following commands contact external services. The CrewAI test also spends model credits. Configure `LLM_API_KEY`, `LLM_BASE_URL` and `MODEL_FAST` in `.env` for the model provider. Use a disposable cache directory for the live test so it cannot replace the recording snapshots.

```bash
python -m pytest -q -m integration tests/integration
python -m benchmarks.time_research
scratch=$(python -c 'import tempfile; from pathlib import Path; print(Path(tempfile.mkdtemp()).as_posix(), end="")') && EDGAR_CACHE_DIR="$scratch/edgar" OWNERSHIP_CACHE_DIR="$scratch/ownership" EDGAR_CACHE_MODE=refresh CREWAI_TRACING_ENABLED=false OTEL_SDK_DISABLED=true python -m pytest -s -m integration tests/test_crew.py::test_crew_runs_end_to_end
```

### What the results establish

The [scoring results](../benchmarks/results_v1.json) show 7 contradictions, 10 agreements and 13 non-comparable pairs classified correctly. Contradiction precision, recall and F1 were each 1.00. **All seven conflicts were planted.** Of 30 pairs, 29 were synthetic and one was a real agreement. This measures rule coverage on extracted observations, not extraction accuracy or performance on unseen issuers.

| [Measured path](../benchmarks/research_timing.json) | Trials | Time |
|---|---:|---:|
| Direct pipeline, fresh SEC data | 3 | 2.306 s median |
| Direct pipeline, cached replay | 15 | 1.17 ms median |
| CrewAI with live model and fresh SEC data | 1 successful run | 24.720 s |

These are in-process calls through report generation, not browser latency. The CrewAI result is one observation after the configuration fix, not an average. The cached runs preserved records, sources and UTC timestamps. See the [benchmark methodology](../benchmarks/README.md) for the exact scope. Three-company coverage, a genuine conflicting pair and source reliability scoring remain unverified.
