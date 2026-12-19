# Proposal outline

Hong Kong AI Agents Challenge 2027 · Finance & Business · Topic 1

The proposal follows a financial analyst from a company lookup to a cited report. The core claim to test is whether the workflow helps analysts find and verify conflicting figures faster.

| Slides | Content |
|---|---|
| 1 | Project, team, track and the decision the product supports. |
| 2–4 | Present the [Problem section](#problem). |
| 5–7 | Present the [Solution section](#solution). |
| 8–10 | Present the [Architecture section](#architecture). |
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

## Solution

### Slide 5 · Start with a company lookup

Enter a company name or ticker to see the figures, reporting dates and filing links in one Streamlit report. Demonstrate the JD.com lookup and open the SEC EDGAR citation for a filing figure. The app also includes a historical JD.com sample for use without live SEC access.

### Slide 6 · Compare conflicting claims at the source

When the system flags a difference, open the comparison to see each figure, its unit, date, publisher and source link. The UI test uses labeled synthetic claims of 100 CNY and 125 CNY for the same metric and period. The two figures are 20% apart relative to the larger figure, so the 10% rule flags them for review.

### Slide 7 · See how much evidence disagrees

The interface shows the prototype risk level and the fraction of comparable groups that were flagged. The level summarizes disagreement in the collected evidence. The screen explains when there are no comparable figures from distinct sources.

## Architecture

### Slide 8 · Research and evidence

Streamlit calls the analysis pipeline. The Research stage currently supports JD.com via SEC EDGAR with live retrieval and a file cache. Evidence records keep the metric, value, unit, date and source ID. Source metadata links the record to the original document. The report displays whether the data was fetched live or read from cache and when it was retrieved.

### Slide 9 · Verification and risk

Verification groups matching metrics and units by fiscal period, event date or transaction ID. A shared source origin counts once toward the distinct-source requirement. A group is flagged when the spread exceeds 10% of the larger value, or 0.5 percentage points for ownership percentages. Risk uses the share of comparable groups flagged to assign low, medium or high.

### Slide 10 · Report and interface

The pipeline passes the same findings to the Markdown report and the Streamlit comparison. Use the live or cached JD.com filing to demonstrate citation provenance and a labeled synthetic input to demonstrate the two-source comparison. Independent live comparisons and the three-company checkpoint still need validation.
