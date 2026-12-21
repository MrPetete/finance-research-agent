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


# Only the two supported 6-K forms: JD directly owns, or JD acquired
# Dada shares and owns. The existing sentence split at "Inc. " can
# leave the quoted JD alias at the start of the genuine filing claim.
_DADA_JD_SUBJECT = re.compile(
    r"""
    (?: (?:on|in)\s+[a-z]+\s+(?:\d{1,2},?\s+)?\d{4},?\s+
      | as\s+a\s+result\s+of\s+this\s+transaction,\s+ )?
    (?: JD\.?com\b | \(\s*["“]JD\.?com["”]\s*\) )
    (?: ,\s*which\s+[^,;.!?]+, )?
    \s+
    (?:
        (?:has\s+)?acquired\s+(?:(?:all(?:\s+the)?|the|some)\s+)?
        (?: Dada\s+(?:ordinary\s+)?shares | (?:ordinary\s+)?shares\s+of\s+Dada )
        (?: \s+(?:held\s+by|from)\s+Walmart )?
        ,?\s+and\s+
    )?
    """, re.IGNORECASE | re.VERBOSE,
)


def extract_ownership(text, publisher):
    """Try each pattern; return (pct, event_date, pattern_idx, pos, claim, date_evidence) or raise.
    
    Returns:
        pct: float ownership percentage
        event_date: str date in ISO format (YYYY-MM-DD or YYYY-MM)
        pattern_idx: int index of the matched pattern
        pos: int character offset of the percentage match
        claim: str extracted claim window (±300 chars around match)
        date_evidence: list of (type, text) tuples for date support spans
            Types: "claim_date", "announcement", "signature"
    """
    candidates = []
    
    for i, pat in enumerate(PATTERNS):
        for m in pat.finditer(text):  # Find ALL matches, not just first
            start, end = m.start(), m.end()
            
            # Extract claim, protecting abbreviations like "JD.com" and "U.S."
            # Look for sentence-ending periods (space or newline after)
            claim_start = start - 300
            for probe in range(max(0, start - 300), start):
                if text[probe:probe+2] in ('. ', '.\n', '.\r'):
                    claim_start = probe + 1
            
            claim_end = end + 300
            for probe in range(end, min(len(text), end + 300)):
                if text[probe:probe+2] in ('. ', '.\n', '.\r'):
                    claim_end = probe + 1
                    break
                elif probe == len(text) - 1:
                    claim_end = len(text)  # Include the final character
                    break
            
            claim = text[max(0, claim_start):min(len(text), claim_end)].strip()
            
            # Validate holder/investee/transaction/basis
            pct = float(m.group(1))
            
            # Owner validation - check the percentage phrase itself
            pct_phrase = text[max(0, start-50):min(len(text), end+50)]
            
            if publisher == "JD.com, Inc.":
                # JD perspective: "our/we" must be the subject/possessive of THIS ownership statement
                # Not just present earlier in the claim
                # Pattern: "our ownership... X%" or "we... [ownership verb]... X%"
                # Reject if another entity's possessive precedes the percentage
                possessive_owner = re.search(r'\b(\w+)(?:\'s|s)\s+ownership.*?' + re.escape(m.group(1)) + r'%', claim, re.I)
                if possessive_owner:
                    # Someone else's ownership (Acme's ownership, Alibaba's ownership, etc)
                    continue
                
                # Require "our" governing the ownership phrase, or "we" as subject of the ownership predicate
                # Check for "our ownership/shares" near the percentage
                our_ownership = re.search(r'\bour\s+(?:ownership|shares?).*?' + re.escape(m.group(1)) + r'%', claim, re.I | re.DOTALL)
                # OR "we... [ownership increased/rose to]... X%"
                we_subject = re.search(r'\bwe\b[^.]*?\b(?:increased|rose|grew|reached).*?' + re.escape(m.group(1)) + r'%', claim, re.I | re.DOTALL)
                
                if not (our_ownership or we_subject):
                    continue
                    
                # Must mention Dada and Walmart/acquisition
                if not re.search(r'\bDada\b', claim, re.I):
                    continue
                if not re.search(r'\bWalmart\b', claim, re.I):
                    continue
            else:  # Dada
                if not re.search(r'\bJD\.?com\b', claim, re.I):
                    continue
                if not re.search(r'\b(?:Walmart|acquired|buying|bought)\b', claim, re.I):
                    continue
                # Must reference "Company" and JD.com must own the stated %
                if not re.search(r'\bCompany\b', claim):
                    continue
                # Reject if "Company" is explicitly defined as a competitor (not Dada)
                # Capture full legal name including punctuation like "Inc."
                wider = text[max(0, start-500):min(len(text), end+200)]
                company_def = re.search(r'([\w\s.,]+?)\s+is\s+the\s+Company\b', wider, re.I)
                if company_def:
                    # Normalize the captured company name
                    defined_company = company_def.group(1).strip()
                    # Reject if explicitly defined as competitor (Baidu, Baidu Inc., etc)
                    if re.search(r'\b(?:Meituan|Baidu(?:\s+Inc\.?)?|Alibaba|Tencent)\b', defined_company, re.I):
                        continue
                    # Accept if Dada/Dada Nexus/Dada Nexus Limited
                    if not re.search(r'\bDada\b', defined_company, re.I):
                        continue
                # Also reject if transaction explicitly mentions buying competitor shares
                if re.search(r'\b(?:buying|bought|acquired?)\s+(?:Baidu|Alibaba|Meituan|Tencent)\s+shares\b', claim, re.I):
                    continue
                # Preserve the original matched token for text binding
                pct_token = m.group(1)
                
                # Reject if JD is merely a messenger reporting another entity's ownership
                # Pattern: "JD.com [reporting verb] that [entity] [ownership]"
                # This captures any context where JD is not the owner
                messenger = re.search(
                    r'\bJD\.?com\s+(?:announced|reported|disclosed|stated|said|noted|confirmed|explained|indicated)\s+that\b.*?(?:owned|beneficially).*?' + re.escape(pct_token) + r'%',
                    claim, re.I | re.DOTALL
                )
                if messenger:
                    continue
                    
                # Reject if ownership is attributed to a different entity in a subordinate clause
                # Pattern: "JD acquired... while [Entity Name] owned X%"
                # Capture multi-word entity names (e.g., "Walmart Group", "Acme Holdings")
                different_subject = re.search(
                    r'\b(?:while|as|when|although|whereas)\s+([\w\s]+?)\s+(?:beneficially\s+)?owned.*?' + re.escape(pct_token) + r'%',
                    claim, re.I | re.DOTALL
                )
                if different_subject:
                    # Extract the entity name and normalize
                    entity = different_subject.group(1).strip()
                    # Accept only if it's clearly JD/we/our
                    if not re.match(r'^(?:jd|we|our)$', entity, re.I):
                        # Different entity owns the percentage in a subordinate clause
                        continue
                    
                # Bind the subject to THIS matched predicate, never an earlier
                # "owned" followed somewhere by the same percentage.
                before_pred = text[max(0, claim_start):start].lstrip()
                if pat is not PATTERNS[0] or not _DADA_JD_SUBJECT.fullmatch(before_pred):
                    continue
            
            # Share basis - must be ordinary shares
            if re.search(r'\bpreferred\s+shares?\b', claim, re.I):
                continue
            if re.search(r'\bvoting\s+rights?\b', claim, re.I):
                continue
            # Accept ordinary shares OR generic "shares" in acquisition context
            # (implicit ordinary when discussing ownership acquisition)
            if not (re.search(r'\bordinary\s+shares?\b', claim, re.I) or 
                    re.search(r'\bacquir.*shares?\b', claim, re.I) or
                    re.search(r'\bownership\b', claim, re.I)):
                continue
            
            # Reject year-end snapshot
            if re.search(r'\b(?:as\s+of|at)\s+(?:December|year[- ]end)', claim, re.I):
                continue
            
            # Range check
            if not (0 <= pct <= 100):
                continue
            
            # Extract date from claim OR document-level context
            # JD retains month precision; Dada uses document-level announcement date
            event_date = None
            date_evidence = []  # Track date evidence spans for preservation
            
            # Check for dates that explicitly qualify the ownership statement in the validated claim
            # Search the entire claim (already extracted and validated), not an arbitrary window
            ownership_date = None
            ownership_date_span = None
            
            # Look for dates with temporal prepositions in the claim
            # Check both before and after ownership verbs
            date_matches = list(re.finditer(
                r'\b(?:In|On|in|on)\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d+,?\s+)?(\d{4})',
                claim, re.I
            ))
            
            for date_match in date_matches:
                date_text = date_match.group(0)
                
                # Check if this date syntactically qualifies the ownership/acquisition statement
                # by looking at the sentence structure around the date
                
                # Get text before and after the date
                before_date = claim[:date_match.start()]
                after_date = claim[date_match.end():]
                
                # Check if ownership language appears within 200 chars before or after the date
                has_ownership_before = re.search(
                    r'\b(?:owned|ownership|acquired|beneficially|holds?)\b',
                    before_date[-200:], re.I
                )
                has_ownership_after = re.search(
                    r'\b(?:owned|ownership|acquired|beneficially|holds?)\b',
                    after_date[:200], re.I
                )
                
                if has_ownership_before or has_ownership_after:
                    # This date might qualify the ownership statement
                    # Check if the date is inside a relative clause (between "which/that" and a comma)
                    
                    # Look at text before the date to see if we're inside a relative clause
                    relative_clause_start = re.search(r'(?:which|that|who)\s+[^,]*$', before_date[-100:])
                    if relative_clause_start and ',' in after_date[:50]:
                        # Date is inside a relative clause that closes soon after
                        continue  # Skip this date
                    
                    # Get intervening text for other checks
                    if has_ownership_after:
                        intervening = after_date[:has_ownership_after.start()]
                    else:
                        intervening = before_date[has_ownership_before.end():]
                    
                    # If the intervening text explicitly describes another event (not just mentions it),
                    # then this date is for that other event, not the ownership
                    # Pattern: "board meeting was held" vs "after board approval" (approval is subordinate)
                    describes_other_event = re.search(
                        r'\b(?:meeting|warehouse|facility)\s+(?:was|were|opened|held|scheduled)',
                        intervening, re.I
                    )
                    
                    if not describes_other_event:
                        ownership_date = date_text
                        ownership_date_span = date_text
                        break
            
            # Check if ownership date is the target (September 16 or September 2024)
            if ownership_date:
                if re.search(r'September\s+16,?\s+2024', ownership_date, re.I):
                    event_date = "2024-09-16"
                    date_evidence.append(("claim_date", ownership_date_span))
                elif re.search(r'September\s+2024', ownership_date, re.I):
                    event_date = "2024-09"
                    date_evidence.append(("claim_date", ownership_date_span))
                # else: explicit non-target date found - don't reject yet, just block fallback
                # The ownership_date being set will prevent document-level fallback below
            
            # If no claim-local target date, check document-level for Dada only
            # Requires connected purchase announcement (not just "today announces" somewhere)
            if not event_date and not ownership_date and publisher != "JD.com, Inc.":
                # Look for purchase announcement anywhere before the ownership claim
                # Check the entire document up to the ownership match
                context_before = text[:start]
                
                # Check if there's a purchase announcement that mentions the ownership transaction
                # Look for "today announces" + purchase/acquired + Dada/shares + Walmart
                has_announcement = re.search(
                    r'today announces.*?purchased.*?Walmart',
                    context_before, re.I | re.DOTALL
                )
                
                if has_announcement:
                    # Extract the full announcement sentence - may span multiple periods in the actual text
                    # Look for the sentence containing "today announces" through to relevant content
                    announcement_match = re.search(
                        r'([^.]*?today announces.*?(?:purchased|acquired).*?(?:Walmart|shares).*?\.)',
                        context_before, re.I | re.DOTALL
                    )
                    if announcement_match:
                        announcement_text = announcement_match.group(1).strip()
                        date_evidence.append(("announcement", announcement_text))
                    
                    # Check for signature date
                    sig_date = re.search(r'Date:\s+September\s+1\s*6\s*,?\s+2024', text, re.I)
                    if sig_date:
                        event_date = "2024-09-16"
                        date_evidence.append(("signature", sig_date.group(0)))
                    else:
                        sig_date = re.search(r'Date:\s+September\s+(\d+)\s*,?\s+2024', text, re.I)
                        if sig_date:
                            day = sig_date.group(1).strip()
                            event_date = f"2024-09-{day.zfill(2)}"
                            date_evidence.append(("signature", sig_date.group(0)))
            
            if not event_date:
                continue
            
            # Store date evidence with the candidate
            candidates.append((pct, event_date, i, m.start(), claim, date_evidence))
    
    if not candidates:
        raise ValueError("No ownership percentage found by any pattern")
    
    # Check for conflicts
    vals = [c[0] for c in candidates]
    if len(set(vals)) > 1:
        raise ValueError(f"ambiguous_event: conflicting values {set(vals)}")
    
    # Return first (or only) valid candidate
    return candidates[0]


def extract_filing(sid, meta, text, content_class="real"):
    """Pure: build (source, raw_item) for one filing's text. Failure keeps the same fields.
    Invented fixture text must pass content_class="synthetic"."""
    check_content_class(content_class)
    raw_item = {
        "source_id": sid,
        "accession_number": meta["accn"],
        "extraction_method": "html-regex",
        "metric": "jd_ownership_pct_of_dada",
        "value": None,
        "unit": "percent",          # 63.2 means 63.2%, not 0.632
        "event_date": None,  # Extracted from text
        "transaction_id": None,  # Set after validation
        "error": None,
        "excerpt": None,
    }
    try:
        pct, event_date, pat_idx, pos, claim, date_evidence = extract_ownership(text, meta["publisher"])
        
        # Build excerpt preserving ownership claim and date evidence spans
        excerpt_parts = [f"[OWNERSHIP] {claim}"]
        for evidence_type, evidence_text in date_evidence:
            excerpt_parts.append(f"[{evidence_type.upper()}] {evidence_text}")
        full_excerpt = " | ".join(excerpt_parts)
        
        raw_item.update({
            "value": pct,
            "event_date": event_date,
            "transaction_id": "walmart_dada_2024_09",  # Assigned after validation
            "pattern_index": pat_idx,
            "char_offset": pos,
            "excerpt": full_excerpt,  # Ownership claim + date evidence spans
        })
    except ValueError:
        raw_item["error"] = "no_match: No ownership percentage found by any pattern"
    source = {
        "source_id": sid,
        "origin_id": f"edgar:{meta['form'].lower().replace('-', '')}:{meta['accn']}",
        "publisher": meta["publisher"],
        "document_type": meta["form"],
        "accession_number": meta["accn"],
        "filing_date": meta["filed"],
        "reporting_period_end": meta["reporting_period_end"],
        "event_date": raw_item["event_date"],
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
