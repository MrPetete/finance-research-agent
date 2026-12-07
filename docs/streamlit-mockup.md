# Streamlit mockup

Keep the company input visible above the report so the user can try another name or ticker.

```text
Finance Research Agent
Company name or ticker
[ Tencent or 0700.HK                 ] [ Analyze ]
```

After analysis, show the report below the same input:

```text
Tencent Holdings · 0700.HK
Illustrative data

Summary                              Risk: Medium
Two sources give different revenue figures.
Check the reporting period and consolidation scope.

Revenue comparison · Sample period
Annual report                        Financial analysis
HK$500 billion                       HK$520 billion
Source A · p. 42                     Source B · para. 3
Difference: HK$20 billion

Next step
Check whether both sources use the same definition of revenue.
```

The [Week 1 implementation](../app/streamlit_app.py) connects the form to `src.orchestrator.analyze(company)` and displays its Markdown output. The separate JD.com sample shows the historical FY2025 EDGAR revenue reported by Hans. The Tencent comparison above is the Week 2 layout reference. Real comparisons will need compatible metrics, periods and currencies from independent sources.
