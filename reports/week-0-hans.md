# Week 0 Report — Hans
**Period:** Dec 2–8, 2026  
**Role:** Data Engineer  
**Submitted:** 4 December 2026

---

## Completed this week

### Phase 1 — Environment setup and baseline testing
- Cloned `github.com/MrPetete/finance-research-agent` branch `dev`, commit `2da280ef` — matches DECISIONS.md baseline exactly
- Created isolated Python 3.11.7 venvs: `repo/.venv` (pytest + python-dotenv only) and `starter/.venv` (pdfplumber + pytest, pinned)
- **Pete's 6 baseline tests: 6/6 passed** (0.18s)
- **Starter fixture tests: 2/2 passed** (0.94s)
- `inspect_fixture.py` verified: returns correct `company`/`sources`/`raw_data` shape; S01 HKD 52.0M vs S02 HKD 50.0M discrepancy confirmed

### Phase 2 — Source feasibility research
- Read HKEXnews Terms of Use in full: **automated access, TDM and AI use explicitly prohibited** (Section 5). HKEXnews is blocked.
- Read SEC EDGAR access policy: **free, explicitly open for programmatic access**, declared User-Agent required, 10 req/s limit
- Read DATA.GOV.HK terms: open licence, but only aggregate market statistics — not per-company financials
- Confirmed JD.com (CIK 0001549802), Alibaba (CIK 0001577552) and Tencent Music (CIK 0001744676) all have current 20-F filings on EDGAR via `data.sec.gov` API (called directly, no auth)
- Confirmed JD.com IR site has direct PDF annual report links (ir.jd.com)

### Phase 3 — Real-data proof of concept
- Built `poc/collect.py`: EDGAR XBRL collector returning Pete's `{company, sources, raw_data}` interface
- Built `poc/test_b_dada.py`: HTM text extractor for ownership percentages
- **Test A result:** JD FY2025 net revenue = **CNY 1,309,085,000,000** (XBRL tag `RevenueFromContractWithCustomerExcludingAssessedTax`, acc `0001193125-26-157870`, filed 2026-04-16) — exact match to expected value
- **Test B result:** JD ownership of Dada after Sept 2024 Walmart acquisition = **63.2%** from both independently authored EDGAR filings (JD 20-F acc `0001193125-25-083473`; Dada 6-K acc `0001104659-24-100255`)
- One real failure caught and fixed: initial regex hit the 2022 consolidation passage (52%) instead of the 2024 acquisition. Fixed with `html.unescape()` and targeted pattern.

### Phase 4 — W0 cleanup and handoff
- SSL fix applied across all PoC scripts: `certifi` CA bundle, assert on startup
- SEC contact email now configurable via `SEC_UA` environment variable (no hardcoded email)
- `origin_id` standardised: `edgar:20f:…`, `edgar:6k:…` (no dashes in form type)
- Added `event_date`, `reporting_period_end`, `currency` to source records
- **10/10 tests passed** including 3 new regression tests: 52% wrong-passage, 63.2% acquisition, 63.4% later-period

---

## Test results (actual)

| Suite | Result |
|-------|--------|
| Pete's baseline (`repo/`) | 6/6 passed |
| Starter fixture (`starter/`) | 2/2 passed |
| PoC error + regression (`poc/`) | 10/10 passed |

---

## Blockers

| Blocker | Status |
|---------|--------|
| HKEXnews data rights | **Blocked** — explicit ToU prohibition. Requires written permission from HKEX (info@hkex.com.hk). Not needed for W1; EDGAR covers JD.com. |
| `.env` / API keys | Not configured. Not needed for W0 (all EDGAR API calls are unauthenticated). Needed for Pete's LLM agents in W1. |
| Pete schema confirmation | **Pending** — `handoff/PETE_INTERFACE.md` sent for review. 7 decisions listed. No merge until confirmed. |

---

## Changes from original plan

| Original plan | Actual |
|---------------|--------|
| W0 Hans task: "Research HKEx website structure, test Playwright scraping" | HKEXnews scraping is explicitly prohibited by ToU. Switched to SEC EDGAR as primary source. |
| W0 Hans task: "Download 3–5 sample annual reports (PDF)" | Used EDGAR XBRL API instead (structured JSON, more reliable than PDF parsing for numeric data). PDF path validated via starter fixture pdfplumber. |
| ChromaDB and PyMuPDF listed as W0 tools | Neither installed. Not prerequisites. PyMuPDF has AGPL licensing concern; pdfplumber (MIT) used instead. |
| IR website as second independent source | Ruled out: IR copy of the same EDGAR filing is not an independent origin. Second origin must be from a different filer. |
| GitLab repository | Team moved to GitHub before W0 (noted in Pete's report). |

---

## Sample output (for Phong's UI design)

```json
{
  "company": "JD.com, Inc.",
  "sources": [
    {
      "source_id": "S01",
      "origin_id": "edgar:20f:0001193125-26-157870",
      "publisher": "U.S. Securities and Exchange Commission / EDGAR",
      "document_type": "20-F",
      "filing_date": "2026-04-16",
      "reporting_period_end": "2025-12-31",
      "currency": "CNY",
      "content_class": "real"
    }
  ],
  "raw_data": [
    {
      "source_id": "S01",
      "extraction_method": "xbrl",
      "metric": "net_revenue",
      "unit": "CNY",
      "value": 1309085000000,
      "value_millions": 1309085,
      "fiscal_year_end": "2025-12-31",
      "error": null
    }
  ]
}
```

---

## Next week (W1 — Dec 9–15)

- Move `poc/collect.py` logic into `src/tools/collect.py` once Pete confirms schema
- Build HTM section-targeted extractor (replace full-document regex with section search)
- Write W1 collector test against JD FY2025 20-F
- Add local file cache (save fetched EDGAR responses; avoid re-fetching on each run)
- Share `handoff/PETE_INTERFACE.md` with Pete; agree field names before merging
