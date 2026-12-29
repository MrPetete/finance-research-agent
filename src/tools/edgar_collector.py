"""
Minimal EDGAR collector for Finance Research Agent PoC.
Returns company/sources/raw_data compatible with Pete's run_research() interface.
No paid APIs, no scraping, no hardcoded expected values.
"""
import math
import json, gzip, time, re, urllib.request, urllib.error, ssl
from datetime import date, datetime, timezone

from src.tools.sec_ua import sec_user_agent, check_content_class

try:
    import certifi
    _SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    _SSL_CTX = None  # shortcut: falls back to system certs, upgrade if certifi unavailable

assert _SSL_CTX is not None, (
    "certifi not installed — HTTPS cert verification unavailable. "
    "Run: pip install certifi"
)

RATE_DELAY = 0.15  # stay well under 10 req/s
MAX_RETRIES = 3

def _get(url):
    """GET with declared UA, retries and timeout. Returns bytes."""
    req = urllib.request.Request(url, headers={
        "User-Agent": sec_user_agent(),  # checked per request, not at import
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


# stable logical names, independent of the XBRL tag
TAG_METRICS = {"RevenueFromContractWithCustomerExcludingAssessedTax": "net_revenue"}


def find_filing(submissions, accn):
    """Return the submissions 'recent' row for accession accn, or None if not listed there."""
    r = submissions["filings"]["recent"]
    for i, a in enumerate(r["accessionNumber"]):
        if a == accn:
            return {"form": r["form"][i], "filed": r["filingDate"][i],
                    "period": r["reportDate"][i], "doc": r["primaryDocument"][i]}
    return None


def _jd_window_start(cik_int, tag, unit, fiscal_year_end, metric):
    # Only the named JD research path has a reviewed Jan-Dec duration.
    if (cik_int == 1549802 and tag == "RevenueFromContractWithCustomerExcludingAssessedTax"
            and unit == "CNY" and metric == "Revenue"
            and fiscal_year_end in ("2024-12-31", "2025-12-31")):
        return fiscal_year_end[:4] + "-01-01"
    return None


def _jd_name(name):
    return isinstance(name, str) and re.sub(r"[\s.,]", "", name).casefold() == "jdcominc"


def _jd_date(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _jd_revenue(facts, subs, tag, unit, start, end):
    # The requested CIK alone does not establish whose responses we received.
    for payload in (subs, facts):
        cik = str(payload.get("cik", ""))
        if not re.fullmatch(r"[0-9]{1,10}", cik) or int(cik) != 1549802:
            raise KeyError("JD issuer identifier mismatch")
    if not _jd_name(subs.get("name")) or not _jd_name(facts.get("entityName")):
        raise KeyError("JD issuer name mismatch")
    rows = facts["facts"]["us-gaap"][tag]["units"][unit]
    matches = [r for r in rows if r.get("start") == start and r.get("end") == end
               and r.get("form") in ("20-F", "20-F/A") and r.get("fp") == "FY"]
    if not matches:
        raise KeyError("No exact JD annual duration")
    if any(not _jd_date(r.get("filed")) or r["filed"] < end for r in matches):
        raise KeyError("Invalid JD filing date")
    winner = max(matches, key=lambda r: r["filed"])
    for row in matches:
        if row["filed"] != winner["filed"]:
            continue
        val = row.get("val")
        if type(val) not in (int, float) or not math.isfinite(val) or val <= 0:
            raise KeyError("Invalid JD annual revenue")
        if any(row[k] != winner[k] for k in ("accn", "form", "val")):
            raise KeyError("Ambiguous JD annual facts")
    acc = winner["accn"]
    recent = subs["filings"]["recent"]
    if not isinstance(acc, str) or not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", acc):
        raise KeyError("Invalid JD accession")
    numbers = recent["accessionNumber"]
    if not isinstance(numbers, list) or numbers.count(acc) > 1:
        raise KeyError("Invalid JD filing list")
    filing = find_filing(subs, acc)
    # A later annual report may include an earlier comparative observation.
    if filing and (filing["form"] != winner["form"] or filing["filed"] != winner["filed"]
                   or not _jd_date(filing["period"]) or not end <= filing["period"] <= winner["filed"]
                   or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.html?", filing["doc"] or "")):
        raise KeyError("Inconsistent JD filing identity")
    return winner


def build_result(company_name, cik_int, tag, unit, fiscal_year_end, metric=None, content_class="real"):
    """
    Full pipeline: fetch submissions + companyfacts, extract one XBRL value.
    Every source field comes from the filing that supplied the value, not the latest filing.
    On a missing value, raw_data keeps its fields with value=None and error set.
    content_class: "real" for genuine SEC data (even if cached); callers feeding invented fixtures must pass "synthetic".
    Returns dict with keys: company, sources, raw_data.
    """
    result, _ = _collect(company_name, cik_int, tag, unit, fiscal_year_end, metric, content_class, datetime.now)
    return result


def _collect(company_name, cik_int, tag, unit, fiscal_year_end, metric, content_class, now):
    """Capture Company Facts receipt once, before parsing or writing the cache."""
    check_content_class(content_class)
    metric = metric or TAG_METRICS.get(tag)
    if not metric:
        raise ValueError(f"No logical metric name for tag {tag}; pass metric=")
    subs = get_submissions(cik_int)
    facts = get_companyfacts(cik_int)
    captured = now(timezone.utc)
    start = _jd_window_start(cik_int, tag, unit, fiscal_year_end, metric)
    if start:
        subs = subs if isinstance(subs, dict) else {}
        facts = facts if isinstance(facts, dict) else {}
    # currency only for monetary units (ISO 4217-style code); not shares/pure
    currency = unit if re.fullmatch(r"[A-Z]{3}", unit) else None
    browse = f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik_int:010d}&type=20-F"

    source = {
        "source_id": "S01",
        "origin_id": None,
        "publisher": "U.S. Securities and Exchange Commission / EDGAR",
        "document_type": None,
        "accession_number": None,
        "filing_date": None,
        "reporting_period_end": None,
        "event_date": None,
        "currency": currency,
        "entity_name": subs.get("name"),
        "cik": str(cik_int),
        "url": browse,
        "content_class": content_class,
        "acquisition_mode": "edgar-api",
        "use_basis": (
            "EDGAR public filing content is free to access and reuse per SEC webmaster FAQ "
            "(https://www.sec.gov/about/webmaster-frequently-asked-questions). "
            "Declared User-Agent per fair-access policy."
        ),
        "retrieved_at": captured.date().isoformat(),
    }
    raw = {
        "source_id": "S01",
        "extraction_method": "xbrl",
        "metric": metric,
        "xbrl_tag": tag,
        "value": None,
        "unit": unit,
        "event_date": None,
        "error": None,
        "label": None,
    }
    try:
        raw["label"] = facts.get("facts", {}).get("us-gaap", {}).get(tag, {}).get("label")
        if start and not _jd_name(company_name):
            raise KeyError("JD request name mismatch")
        entry = (_jd_revenue(facts, subs, tag, unit, start, fiscal_year_end) if start
                 else xbrl_annual_value(facts, tag, unit, fiscal_year_end))
    except (AttributeError, IndexError, TypeError, OverflowError) as exc:
        if not start:
            raise
        raw["error"] = f"no_xbrl_value: malformed JD filing ({type(exc).__name__})"
        return {"company": company_name, "sources": [source], "raw_data": [raw]}, captured
    except KeyError as e:
        raw["error"] = f"no_xbrl_value: {e.args[0]}"
        return {"company": company_name, "sources": [source], "raw_data": [raw]}, captured

    accn = entry["accn"]
    filing = find_filing(subs, accn)
    source.update({
        "origin_id": f"edgar:{entry['form'].lower().replace('-', '')}:{accn}",
        "document_type": entry["form"],
        "accession_number": accn,
        "filing_date": entry["filed"],
        "reporting_period_end": entry["end"],
    })
    base = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{accn.replace('-', '')}"
    # filings outside submissions 'recent' have no known primary doc: use that accession's index page
    source["url"] = f"{base}/{filing['doc']}" if filing else f"{base}/{accn}-index.htm"
    raw.update({
        "value": entry["val"],
        "value_millions": round(entry["val"] / 1_000_000),
        "fiscal_year_end": entry["end"],
        "fiscal_year_start": entry.get("start"),
        "form": entry["form"],
        "filed": entry["filed"],
        "accession_number": accn,
    })
    return {"company": company_name, "sources": [source], "raw_data": [raw]}, captured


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
