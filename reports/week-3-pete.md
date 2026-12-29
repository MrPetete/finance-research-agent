# Week 3 Report - Pete

**Week:** Dec 23–29, 2026 | **Checkpoint:** Dec 28 | **Role:** Agent Developer

## What I completed

I built a [30-pair benchmark](../benchmarks/verification_v1.json), wrote the scorer and timed the JD.com report. I also fixed a live CrewAI failure: the configured model rejected `temperature=0`. Removing that override let the same model finish the four-agent run. The integration test now checks both ownership claims, revenue, risk and all three filing links.

## Results for the proposal

The verifier matched all 30 labels: 7 contradictions, 10 agreements and 13 pairs that could not be compared. It caught all seven planted conflicts with no false alarms (precision 1.00, recall 1.00, F1 1.00). The [case results](../benchmarks/results_v1.json) cover already-extracted figures. We designed 29 synthetic pairs; the one real pair was the JD/Dada agreement. This does not measure accuracy on unseen filings or the quality of extraction.

| JD.com report path | Runs | Time to Markdown |
|---|---:|---:|
| Direct Python pipeline, fresh SEC data | 3 | 2.306 s median |
| Direct Python pipeline, cached | 15 | 1.17 ms median |
| CrewAI, live model and fresh SEC data | 1 successful run | 24.720 s |

All successful runs finished within five minutes. Cached replays preserved the source records and retrieval timestamps. [Timings](../benchmarks/research_timing.json) exclude startup and browser rendering. Streamlit calls the direct pipeline. CrewAI is a separate run that needs an online model even when the filings are cached.

## How to reproduce

From the repo root in the project environment:

```bash
python -m benchmarks.evaluate
python -m pytest -q -m 'not integration' -p no:cacheprovider
```

I reproduced the predictions twice. The offline suite passed 341 tests. Separately, both live SEC tests and the live CrewAI test passed. The [technical guide](../docs/technical-guide.md) covers cache preparation, live test credentials and demo steps.

## Blockers and handoff

- Phong can record the cached JD agreement now. For a conflict, show the labeled synthetic W3-29 example (34% vs 36%) separately. Click **Test how conflicts are flagged** to run it offline through the verifier and risk agent without changing the JD filings. Move Source B to 34% to show agreement, then use **Back to report**.
- We still need confirmation of deployment and any additional company collectors. Until then, describe the working scope as JD.com only. Keep a local cached demo as backup.
- Before submission I'll check the final build on the recording machine and review the slides against the saved results.
