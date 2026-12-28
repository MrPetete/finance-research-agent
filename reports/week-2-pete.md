# Week 2 Report - Pete

**Week:** Dec 16–22, 2026 | **Role:** Agent Developer

## What I completed

I connected the verification, risk and report stages to Hans's [ownership collector](https://github.com/MrPetete/finance-research-agent/pull/13). The JD report now cites FY2024 revenue of CNY 1,158,819,000,000 and compares two claims about JD's stake in Dada. JD's 20-F and Dada's 6-K both report 63.2%. Only the stake has two sources.

- I grouped the ownership claims by transaction. JD gives September 2024, while Dada gives a September 16 announcement date. The report keeps both dates and links to both filings.
- The verifier skips failed extractions and won't count two extracts of one filing as independent evidence. It keeps the original numbers rather than averaging them. It flags ownership differences above 0.5 percentage points and other positive amounts more than 10% apart relative to the larger value.
- The report shows which rule triggered a conflict, preserves original retrieval times and distinguishes metrics when a publisher repeats. It warns about missing evidence and omits the risk rating when there is nothing to compare.

At the Dec 22 checkpoint (`8ee4324`), 338 tests passed with three integration tests excluded. The real filings agreed, so we used synthetic disagreements to test the conflict display.

## Blockers and changes from plan

We demonstrated one company lookup rather than three. The two ownership filings come from different issuers on the same platform, SEC EDGAR. We deferred LLM verification and kept comparison rules in Python. The timed live CrewAI check carried over to Week 3.

## Offline replay correction (Dec 28)

My first offline run returned revenue alone. I checked only `data/cache/edgar` and missed the separate `data/cache/ownership` directory. After both caches were populated, Streamlit's Analyze test returned all three citations with external connections blocked. No collector change was needed. Each demo laptop needs its own populated caches.

## How to check

From the repo root in Git Bash, after [preparing both caches](../docs/technical-guide.md):

```bash
EDGAR_CACHE_MODE=offline python -m streamlit run app/streamlit_app.py --server.address=127.0.0.1
```

Enter `JD` and click **Analyze**, not the FY2025 sample. Expect one matching ownership pair and no flagged comparisons. See [Week 3](week-3-pete.md) for the timed runs and benchmark.
