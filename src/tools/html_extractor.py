"""
Test B: JD.com ownership % of Dada Nexus after Sept 2024 acquisition.
Two separately authored filings — distinct but commercially related origins.
Extracts a stated percentage from filing text; no hardcoded expected value.
"""
import re, gzip, time, urllib.request, urllib.error, json, ssl
from datetime import date

from src.tools.sec_ua import sec_user_agent, check_content_class

try:
    import certifi
    _SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    _SSL_CTX = None

assert _SSL_CTX is not None, (
    "certifi not installed — HTTPS cert verification unavailable. "
    "Run: pip install certifi"
)

RATE_DELAY = 0.15
MAX_RETRIES = 3

FILINGS = {
    "S01": {
        "url": "https://www.sec.gov/Archives/edgar/data/1549802/000119312525083473/d871796d20f.htm",
        "publisher": "JD.com, Inc.",
        "cik": "0001549802",
        "form": "20-F",
        "filed": "2025-04-17",
        "accn": "0001193125-25-083473",
        "reporting_period_end": "2024-12-31",   # fiscal year this 20-F covers
        "event_date": "2024-09-16",              # date of the Dada acquisition event
        "currency": None,                        # percentage — no currency
        "title": "JD.com, Inc. Form 20-F (FY2024)",
    },
    "S02": {
        "url": "https://www.sec.gov/Archives/edgar/data/1793862/000110465924100255/tm2424104d1_6k.htm",
        "publisher": "Dada Nexus Limited",
        "cik": "0001793862",
        "form": "6-K",
        "filed": "2024-09-16",
        "accn": "0001104659-24-100255",
        "reporting_period_end": "2024-09-16",   # 6-K period of report
        "event_date": "2024-09-16",              # announcement date
        "currency": None,
        "title": "Dada Nexus 6-K: JD.com's Acquisition of Dada Shares from Walmart",
    },
}

# regexes tried in order — first match wins per document
PATTERNS = [
    # Dada 6-K: "beneficially owned approximately 63.2% of the Company's total ordinary shares"
    re.compile(r"beneficially\s+owned\s+(?:approximately\s+)?([0-9]+(?:\.[0-9]+)?)%\s+of\s+the\s+Company.s\s+total\s+ordinary\s+shares", re.I),
    # JD 20-F: "our ownership in Dada increased to 63.2%"
    re.compile(r"ownership\s+in\s+Dada\s+increased\s+to\s+([0-9]+(?:\.[0-9]+)?)%", re.I),
    # JD 20-F fallback: "owned approximately X% of ... Dada"
    re.compile(r"owned\s+approximately\s+([0-9]+(?:\.[0-9]+)?)%\s+of\s+(?:the\s+)?issued\s+and\s+outstanding\s+shares\s+of\s+Dada", re.I),
    # generic: "held approximately X% of Dada"
    re.compile(r"held\s+(?:approximately\s+)?([0-9]+(?:\.[0-9]+)?)%[^.]{0,100}?Dada", re.I),
]


def fetch_text(url):
    import html as html_mod
    req = urllib.request.Request(url, headers={
        "User-Agent": sec_user_agent(),  # checked per request, not at import
        "Accept-Encoding": "gzip, deflate",
    })
    for attempt in range(MAX_RETRIES):
        try:
            with urllib.request.urlopen(req, timeout=30, context=_SSL_CTX) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                h = raw.decode("utf-8", errors="replace")
                h = html_mod.unescape(h)  # decode &ldquo; &rsquo; &#160; etc.
                text = re.sub(r"<[^>]+>", " ", h)
                text = re.sub(r"\s+", " ", text)
                return text
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError(f"Failed: {url}")


def extract_ownership(text):
    """Try each pattern; return (pct, match_span_start) or raise."""
    for i, pat in enumerate(PATTERNS):
        m = pat.search(text)
        if m:
            return float(m.group(1)), i, m.start()
    raise ValueError("No ownership percentage found by any pattern")


def extract_filing(sid, meta, text, content_class="real"):
    """Pure: build (source, raw_item) for one filing's text. Failure keeps the same fields.
    Invented fixture text must pass content_class="synthetic"."""
    check_content_class(content_class)
    raw_item = {
        "source_id": sid,
        "extraction_method": "html-regex",
        "metric": "jd_ownership_pct_of_dada",
        "value": None,
        "unit": "percent",          # 63.2 means 63.2%, not 0.632
        "event_date": meta["event_date"],
        "error": None,
        "excerpt": None,
    }
    try:
        pct, pat_idx, pos = extract_ownership(text)
        raw_item.update({
            "value": pct,
            "pattern_index": pat_idx,
            "char_offset": pos,
            "excerpt": text[max(0, pos - 80):pos + 220],
        })
    except ValueError:
        raw_item["error"] = "no_match: no ownership percentage found by any pattern"
    source = {
        "source_id": sid,
        "origin_id": f"edgar:{meta['form'].lower().replace('-', '')}:{meta['accn']}",
        "publisher": meta["publisher"],
        "document_type": meta["form"],
        "accession_number": meta["accn"],
        "filing_date": meta["filed"],
        "reporting_period_end": meta["reporting_period_end"],
        "event_date": meta["event_date"],
        "currency": meta["currency"],   # None: percentage, not monetary
        "url": meta["url"],
        "content_class": content_class,
        "acquisition_mode": "edgar-htm",
        "use_basis": "SEC EDGAR public filing content, free to reuse (SEC webmaster FAQ).",
        "retrieved_at": date.today().isoformat(),
    }
    return source, raw_item


def main():
    result = {"company": "Dada Nexus ownership by JD.com", "sources": [], "raw_data": []}
    for sid, meta in FILINGS.items():
        time.sleep(RATE_DELAY)
        source, raw_item = extract_filing(sid, meta, fetch_text(meta["url"]))
        result["sources"].append(source)
        result["raw_data"].append(raw_item)
        print(f"[{sid}] {meta['title']}: {raw_item['value']}% {raw_item['error'] or ''}")

    print(json.dumps(result, indent=2, ensure_ascii=False))
    return result


if __name__ == "__main__":
    main()
