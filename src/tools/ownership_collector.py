"""Collect JD/Dada ownership evidence from both HTML filings.

Returns both ownership records in one result with unique filing-based source IDs.
"""
import time
from datetime import date

from src.tools import html_extractor as hx
from src.tools.sec_ua import check_content_class


def build_result(company_name="JD.com, Inc.", content_class="real"):
    """Return ownership evidence from both JD 20-F and Dada 6-K filings.
    
    Returns:
        dict with keys: company, sources (list of 2), raw_data (list of 2)
        Each source has a unique deterministic ID based on accession.
        Each raw_data item references its source via source_id.
    """
    check_content_class(content_class)
    
    result = {"company": company_name, "sources": [], "raw_data": []}
    
    # deterministic IDs: HTML namespace + full accession (not just suffix)
    filings = [
        ("html:0001193125-25-083473", hx.FILINGS["S01"]),
        ("html:0001104659-24-100255", hx.FILINGS["S02"]),
    ]
    
    for source_id, meta in filings:
        time.sleep(hx.RATE_DELAY)
        text = hx.fetch_text(meta["url"])
        source, raw_item = hx.extract_filing(source_id, meta, text, content_class=content_class)
        
        # keep the original structure but ensure we're using the deterministic ID
        raw_item["accession_number"] = meta["accn"]
        
        result["sources"].append(source)
        result["raw_data"].append(raw_item)
    
    return result
