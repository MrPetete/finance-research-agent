
from pathlib import Path
import json, os
from src.tools import html_extractor as hx

def test_official_dada_web_excerpt_extracts_date():
    text = (Path(__file__).parent / "dada_sec_web_excerpt.txt").read_text(encoding="utf-8")
    source,raw=hx.extract_filing("html:"+hx.FILINGS["S02"]["accn"],hx.FILINGS["S02"],text,content_class="real")
    m=hx.PATTERNS[0].search(text)
    trace={
      "content_class":"real", "source_kind":"SEC web-parsed excerpt, NOT application live fetch",
      "pattern_match":m.group(0) if m else None,
      "ownership_match_offset":m.start() if m else None,
      "announcement_offset":text.find("today announces"),
      "distance_announcement_to_ownership":m.start()-text.find("today announces") if m else None,
      "last_200_before_match":text[max(0,m.start()-200):m.start()] if m else None,
      "raw_data":raw,"source":source,
      "excerpt_contains_date":bool(raw.get("excerpt") and "September 16, 2024" in raw["excerpt"]),
      "excerpt_contains_announcement":bool(raw.get("excerpt") and "today announces" in raw["excerpt"]),
    }
    path=os.environ.get("SOURCE_TRACE")
    if path:Path(path).write_text(json.dumps(trace,indent=2),encoding="utf-8")
    assert raw["value"] == 63.2 and raw["error"] is None, raw
    assert raw["event_date"] == "2024-09-16",raw
