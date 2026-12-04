"""
Minimal EDGAR collector for Finance Research Agent PoC.
Returns company/sources/raw_data compatible with Pete's run_research() interface.
No paid APIs, no scraping, no hardcoded expected values.
"""
import json, gzip, time, urllib.request, urllib.error, ssl, os
from datetime import date

try:
    import certifi
    _SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    _SSL_CTX = None  # shortcut: falls back to system certs, upgrade if certifi unavailable

assert _SSL_CTX is not None, (
    "certifi not installed — HTTPS cert verification unavailable. "
    "Run: pip install certifi"
)

# SEC requires a declared User-Agent: set SEC_UA=YourApp your@email.com in environment
UA = os.environ.get("SEC_UA", "FinanceResearchAgent contact@example.com")
RATE_DELAY = 0.15  # stay well under 10 req/s
MAX_RETRIES = 3

def _get(url):
    """GET with declared UA, retries and timeout. Returns bytes."""
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept-Encoding": "gzip, deflate",
    })
    for attempt in range(MAX_RETRIES):
        try:
            with urllib.request.urlopen(req, timeout=20, context=_SSL_CTX) as resp:
                raw = resp.read()
                return gzip.decompress(raw) if resp.headers.get("Content-Encoding") == "gzip" else raw
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError(f"Failed after {MAX_RETRIES} attempts: {url}")

def _json(url):
    time.sleep(RATE_DELAY)
    return json.loads(_get(url))


def get_submissions(cik_int):
    """Return EDGAR submissions JSON for a CIK."""
    return _json(f"https://data.sec.gov/submissions/CIK{cik_int:010d}.json")


def get_companyfacts(cik_int):
    """Return EDGAR XBRL companyfacts JSON for a CIK."""
    return _json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik_int:010d}.json")


def latest_annual_accn(submissions, form="20-F"):
    """Return (accession_number, filing_date, period) for the most recent annual form."""
    recent = submissions["filings"]["recent"]
    for form_type, filed, period, accn in zip(
        recent["form"], recent["filingDate"], recent["reportDate"], recent["accessionNumber"]
    ):
        if form_type == form:
            return accn, filed, period
    raise ValueError(f"No {form} found in recent filings")


def xbrl_annual_value(companyfacts, tag, unit, fiscal_year_end):
    """
    Return the value for a specific XBRL tag, unit, and fiscal year end date (YYYY-MM-DD).
    Picks the entry where end==fiscal_year_end, fp=='FY', form in ('20-F','20-F/A').
    Raises KeyError if not found.
    """
    entries = (
        companyfacts.get("facts", {})
        .get("us-gaap", {})
        .get(tag, {})
        .get("units", {})
        .get(unit, [])
    )
    matches = [
        e for e in entries
        if e.get("end") == fiscal_year_end
        and e.get("fp") == "FY"
        and e.get("form") in ("20-F", "20-F/A")
    ]
    if not matches:
        raise KeyError(f"No FY entry for tag={tag} unit={unit} end={fiscal_year_end}")
    # Prefer the most recently filed entry if multiple
    return max(matches, key=lambda e: e.get("filed", ""))


def build_result(company_name, cik_int, tag, unit, fiscal_year_end):
    """
    Full pipeline: fetch submissions + companyfacts, extract one XBRL value.
    Returns dict with keys: company, sources, raw_data.
    """
    subs = get_submissions(cik_int)
    facts = get_companyfacts(cik_int)

    accn, filed, period = latest_annual_accn(subs)
    entry = xbrl_annual_value(facts, tag, unit, fiscal_year_end)

    source = {
        "source_id": "S01",
        "origin_id": f"edgar:20f:{accn}",
        "publisher": "U.S. Securities and Exchange Commission / EDGAR",
        "document_type": "20-F",
        "accession_number": entry["accn"],    # accn from the actual entry, not latest
        "filing_date": entry["filed"],
        "period_of_report": entry["end"],
        "entity_name": subs.get("name"),
        "cik": str(cik_int),
        "url": f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik_int:010d}&type=20-F",
        "content_class": "real",
        "acquisition_mode": "edgar-api",
        "use_basis": (
            "EDGAR public filing content is free to access and reuse per SEC webmaster FAQ "
            "(https://www.sec.gov/about/webmaster-frequently-asked-questions). "
            "Declared User-Agent per fair-access policy."
        ),
        "retrieved_at": date.today().isoformat(),
    }

    raw = {
        "source_id": "S01",
        "xbrl_tag": tag,
        "unit": unit,
        "fiscal_year_end": entry["end"],
        "fiscal_year_start": entry.get("start"),
        "value": entry["val"],
        "value_millions": round(entry["val"] / 1_000_000),
        "form": entry["form"],
        "filed": entry["filed"],
        "accession_number": entry["accn"],
        # context: keep raw evidence for Pete's comparison step
        "label": facts["facts"]["us-gaap"][tag].get("label"),
    }

    return {
        "company": company_name,
        "sources": [source],
        "raw_data": [raw],
    }


if __name__ == "__main__":
    # Test A: JD.com FY2025 net revenue
    result = build_result(
        company_name="JD.com, Inc.",
        cik_int=1549802,
        tag="RevenueFromContractWithCustomerExcludingAssessedTax",
        unit="CNY",
        fiscal_year_end="2025-12-31",
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
