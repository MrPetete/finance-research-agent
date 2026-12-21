"""HTML ownership cache: two-filing result with refresh/auto/offline modes.

Separate namespace from XBRL cache; validates two-source shape.
"""
import hashlib, json, math, os, re, tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

from src.tools import ownership_collector

MODES = ("auto", "refresh", "offline")


class CacheMiss(Exception):
    """offline mode and no usable cache entry."""


def _dir():
    return Path(os.environ.get("OWNERSHIP_CACHE_DIR", "data/cache/ownership"))


def _path(key):
    digest = hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:16]
    return _dir() / f"{key['company_name'].replace(' ', '_')}_{key['content_class']}_{digest}.json"


def _nonblank(x):
    return isinstance(x, str) and bool(x.strip())


def _number(x):
    try:
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
    except OverflowError:
        return False


def _date(x):
    try:
        return isinstance(x, str) and bool(date.fromisoformat(x))
    except (ValueError, ImportError):
        return False


def _utc_ts(x):
    try:
        return datetime.fromisoformat(x).utcoffset() == timedelta(0)
    except (TypeError, ValueError):
        return False


def _valid_result(r, key):
    """Two-filing shape: exactly two sources and two data points, all ownership.
    
    Validates against authoritative metadata mapping for the two target filings.
    """
    if not (isinstance(r, dict) and {"company", "sources", "raw_data"} <= set(r)
            and isinstance(r["sources"], list) and len(r["sources"]) == 2
            and isinstance(r["raw_data"], list) and len(r["raw_data"]) == 2):
        return False
    
    if r["company"] != key["company_name"]:
        return False
    
    # Authoritative metadata for the two target filings
    FILING_METADATA = {
        "0001193125-25-083473": {
            "publisher": "JD.com, Inc.",
            "document_type": "20-F",
            "filing_date": "2025-04-17",
            "reporting_period_end": "2024-12-31",
            "url": "https://www.sec.gov/Archives/edgar/data/1549802/000119312525083473/d871796d20f.htm",
            "origin_id": "edgar:20f:0001193125-25-083473",
        },
        "0001104659-24-100255": {
            "publisher": "Dada Nexus Limited",
            "document_type": "6-K",
            "filing_date": "2024-09-16",
            "reporting_period_end": "2024-09-16",
            "url": "https://www.sec.gov/Archives/edgar/data/1793862/000110465924100255/tm2424104d1_6k.htm",
            "origin_id": "edgar:6k:0001104659-24-100255",
        },
    }
    
    actual_accessions = set()
    actual_source_ids = set()
    
    # check each source-data pair
    for s, d in zip(r["sources"], r["raw_data"]):
        if not (isinstance(s, dict) and isinstance(d, dict)):
            return False
        
        # source_id must match between source and data, and use filing-based HTML format
        sid = s.get("source_id")
        if not (_nonblank(sid) and sid == d.get("source_id")):
            return False
        
        # Enforce html:<full-accession> format (not arbitrary aliases like "S01")
        accn = s.get("accession_number")
        if sid != f"html:{accn}":
            return False
        
        actual_source_ids.add(s["source_id"])
        
        # Validate accession
        accn = s.get("accession_number")
        if not _nonblank(accn):
            return False
        
        # Must be one of our two target filings
        if accn not in FILING_METADATA:
            return False
        
        actual_accessions.add(accn)
        expected = FILING_METADATA[accn]
        
        # Validate against authoritative metadata
        if s.get("publisher") != expected["publisher"]:
            return False
        if s.get("document_type") != expected["document_type"]:
            return False
        if s.get("filing_date") != expected["filing_date"]:
            return False
        if s.get("reporting_period_end") != expected["reporting_period_end"]:
            return False
        if s.get("url") != expected["url"]:
            return False
        if s.get("origin_id") != expected["origin_id"]:
            return False
        
        # Validate accession in raw_data matches source
        if accn != d.get("accession_number"):
            return False
        
        # content_class must match key
        if s.get("content_class") != key["content_class"]:
            return False
        
        # metric and unit must be ownership
        if d.get("metric") != "jd_ownership_pct_of_dada" or d.get("unit") != "percent":
            return False
        
        # Must be successful extraction: value present, no error
        v = d.get("value")
        if v is None or d.get("error"):
            return False
        
        if not _number(v) or v < 0 or v > 100:
            return False
        
        # event_date can be month or day precision, but must be present
        event_date = d.get("event_date")
        if not _nonblank(event_date):
            return False
        
        # Validate date format (YYYY-MM or YYYY-MM-DD)
        if not (re.match(r"^\d{4}-\d{2}(-\d{2})?$", event_date) and (_date(event_date) if len(event_date) == 10 else True)):
            return False
        
        # Must be September 2024 (month or day)
        if not event_date.startswith("2024-09"):
            return False
        
        # Source and raw event_date must agree
        if s.get("event_date") != d.get("event_date"):
            return False
        
        # transaction_id must be present for validated target claims
        if d.get("transaction_id") != "walmart_dada_2024_09":
            return False
        
        # fiscal_year_end must be absent or None for event-based data
        if d.get("fiscal_year_end") is not None:
            return False
        
        # Must have usable excerpt
        if not _nonblank(d.get("excerpt")):
            return False
        
        # Validate other required fields
        if not (_date(s.get("retrieved_at"))):
            return False
    
    # source_id must be unique
    if len(actual_source_ids) != 2:
        return False
    
    # Must have exactly the two expected filings (not duplicates)
    if actual_accessions != set(FILING_METADATA.keys()):
        return False
    
    return True


def _read(path, key):
    """Return the stored envelope, or raise ValueError/OSError if missing, corrupt or for another key."""
    env = json.loads(path.read_text(encoding="utf-8"))
    if env["key"] != key or not _valid_result(env["result"], key):
        raise ValueError("cache entry does not match request or schema")
    if not _utc_ts(env["retrieved_at_utc"]):
        raise ValueError("invalid retrieved_at_utc")
    return env


def _write(path, env):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(env, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def build_result_cached(company_name="JD.com, Inc.", content_class="real", mode="auto"):
    """Return (result, meta) for both ownership filings.
    
    result: {company, sources: [2], raw_data: [2]} with unique source IDs.
    
    meta: {
        "origin": "live"|"cache",
        "retrieved_at_utc": original fetch timestamp,
        "cache_path": str,
        "mode": mode,
        "cache_error": str|None,
        "filings": [
            {"source_id": "...", "accession": "...", "retrieved_at": "..."},
            {"source_id": "...", "accession": "...", "retrieved_at": "..."},
        ]
    }
    
    filings: per-filing provenance with original timestamps from each source.
    """
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, got {mode!r}")
    
    key = {"company_name": company_name, "content_class": content_class}
    path, err = _path(key), None
    
    if mode != "refresh":
        try:
            env = _read(path, key)
            # extract per-filing provenance
            filings = [
                {
                    "source_id": s["source_id"],
                    "accession": s["accession_number"],
                    "retrieved_at": s["retrieved_at"],
                }
                for s in env["result"]["sources"]
            ]
            return env["result"], {
                "origin": "cache",
                "retrieved_at_utc": env["retrieved_at_utc"],
                "cache_path": str(path),
                "mode": mode,
                "cache_error": None,
                "filings": filings,
            }
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError) as e:
            err = f"unusable cache entry ({type(e).__name__}: {e})"
    
    if mode == "offline":
        raise CacheMiss(f"no usable cache for {company_name} at {path}" + (f": {err}" if err else ""))
    
    result = ownership_collector.build_result(company_name, content_class)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    
    # cache only if both extractions succeeded
    if _valid_result(result, key):
        _write(path, {"key": key, "retrieved_at_utc": now, "result": result})
    
    filings = [
        {
            "source_id": s["source_id"],
            "accession": s["accession_number"],
            "retrieved_at": s["retrieved_at"],
        }
        for s in result["sources"]
    ]
    
    return result, {
        "origin": "live",
        "retrieved_at_utc": now,
        "cache_path": str(path),
        "mode": mode,
        "cache_error": err,
        "filings": filings,
    }
