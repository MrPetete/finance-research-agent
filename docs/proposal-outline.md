# Proposal outline

Hong Kong AI Agents Challenge 2027 · Finance & Business · Topic 1

The proposal follows a financial analyst from a company lookup to a cited report. The core claim to test is whether the workflow helps analysts find and verify conflicting figures faster.

| Slides | Content |
|---|---|
| 1 | Project, team, track and the decision the product supports. |
| 2–4 | Present the [Problem section](#problem). |
| 5–7 | Introduce the company lookup and cited report. Walk through the summary, risk level, conflicting figures and supporting sources. |
| 8–10 | Trace the Research, Verification, Risk and Report stages. Show the JD.com Form 20-F example from EDGAR and explain how figures retain their source, currency and reporting period. Show how duplicate copies will be identified before comparison. |
| 11–12 | Explain the value to financial analysts. Show where the report prompts the reviewer to check evidence before acting. |
| 13–15 | Use the weekly summaries for implementation and progress. Report benchmark precision, recall and F1 for contradiction detection once measured. Compare time on the same research task if timing data is available. |
| 16 | Demo the JD.com lookup and its cited sample. Describe current EDGAR coverage and the next milestone for independently sourced comparisons. |

## Problem

### Slide 2 · Every figure needs a source

A financial analyst preparing a company brief can find revenue in a filing, an earnings release, and a news article. Before putting any figure into the brief, they need to check who published it, which fiscal period it covers, and whether it refers to the consolidated company or a business segment. The analyst has to reopen the source when a reviewer asks how the number was obtained.

### Slide 3 · Different reporting periods can look like a contradiction

JD.com reported net revenue of approximately CNY 1,158.819 billion for FY2024 and CNY 1,309.085 billion for FY2025. If the fiscal-year labels disappear when the figures are copied into a brief, the two values can appear to disagree. The analyst needs the period, currency, metric, and filing link next to each figure to interpret the difference. [JD.com Form 20-F for FY2025](https://www.sec.gov/Archives/edgar/data/1549802/000119312526157870/0001193125-26-157870-index.htm)

### Slide 4 · Reviewers need to verify the claim before acting

Analysts and reviewers need to open the exact filing, confirm the fiscal period and metric, and see why a difference was flagged. We will compare the time it takes to verify the same figures with a manual lookup and with the cited report. We will also check whether the prototype distinguishes reporting-period differences from genuine conflicts.
