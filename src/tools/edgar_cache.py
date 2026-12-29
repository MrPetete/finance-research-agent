"""File cache around edgar_collector.build_result.

The cached result keeps the approved company/sources/raw_data shape untouched, including the
original source URLs, accession numbers and retrieved_at. Provenance of *this call* (live vs
cache, original fetch time) is returned separately as `meta`, never inside the result.
"""
import hashlib, json, math, os, re, tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

from src.tools import edgar_collector

MODES = ("auto", "refresh", "offline")
# auto: cache hit -> replay (may be an OLD snapshot, no expiry in W1), otherwise live fetch and store.
# refresh: always fetches live and overwrites; a fetch failure raises and keeps the old entry.
# offline: cache only; never fetches and never reads SEC_UA.


class CacheMiss(Exception):
    """offline mode and no usable cache entry."""


def _dir():
    return Path(os.environ.get("EDGAR_CACHE_DIR", "data/cache/edgar"))


def _path(key):
    digest = hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:16]
    return _dir() / f"cik{key['cik_int']:010d}_{key['fiscal_year_end']}_{digest}.json"


def _nonblank(x):
    return isinstance(x, str) and bool(x.strip())


def _number(x):
    try:
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
    except OverflowError:  # ints too large for float, e.g. 10**350
        return False


def _date(x):
    try:
        return isinstance(x, str) and bool(date.fromisoformat(x))
    except ValueError:
        return False


def _utc_ts(x):
    try:
        return datetime.fromisoformat(x).utcoffset() == timedelta(0)
    except (TypeError, ValueError):
        return False


def _valid_result(r, key):
    """Evidence must match the request. W1 shape: exactly one source and one data point."""
    if not (isinstance(r, dict) and {"company", "sources", "raw_data"} <= set(r)
            and isinstance(r["sources"], list) and len(r["sources"]) == 1
            and isinstance(r["raw_data"], list) and len(r["raw_data"]) == 1
            and isinstance(r["sources"][0], dict) and isinstance(r["raw_data"][0], dict)):
        return False
    s, d = r["sources"][0], r["raw_data"][0]
    v, url = d.get("value"), s.get("url")
    u = urlparse(url) if isinstance(url, str) else None
    start = edgar_collector._jd_window_start(key["cik_int"], key["tag"], key["unit"],
                                            key["fiscal_year_end"], key.get("metric"))
    if start:
        acc = s.get("accession_number")
        form = d.get("form")
        if not (_nonblank(acc) and re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", acc)
                and edgar_collector._jd_name(r["company"]) and edgar_collector._jd_name(s.get("entity_name"))
                and edgar_collector._jd_date(s.get("filing_date")) and s["filing_date"] >= key["fiscal_year_end"]
                and _number(v) and v > 0 and d.get("value_millions") == round(v / 1_000_000)
                and form in ("20-F", "20-F/A") and s.get("document_type") == form
                and s.get("origin_id") == "edgar:" + form.lower().replace("-", "") + ":" + acc
                and d.get("fiscal_year_start") == start and s.get("reporting_period_end") == key["fiscal_year_end"]
                and s.get("currency") == key["unit"] and d.get("metric") == "Revenue"
                and s.get("source_id") == "S01" and d.get("transaction_id") is None
                and d.get("filed") == s.get("filing_date") and d.get("extraction_method") == "xbrl"):
            return False
        base = "https://www.sec.gov/Archives/edgar/data/1549802/" + acc.replace("-", "") + "/"
        if not (isinstance(url, str) and url.startswith(base)
                and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.html?", url[len(base):])):
            return False
    return (r["company"] == key["company_name"] and s.get("cik") == str(key["cik_int"])
            and s.get("content_class") == key["content_class"] and d.get("unit") == key["unit"]
            and d.get("fiscal_year_end") == key["fiscal_year_end"] and d.get("xbrl_tag") == key["tag"]
            and not d.get("error") and _number(v)
            and _nonblank(s.get("source_id")) and s["source_id"] == d.get("source_id")
            and _nonblank(s.get("accession_number")) and s["accession_number"] == d.get("accession_number")
            and u is not None and u.scheme in ("http", "https") and bool(u.hostname)
            and _date(s.get("filing_date")) and _date(s.get("retrieved_at")))


def _jd_checksum(env):
    # Detect accidental edits to new cache entries. This does not authenticate SEC data.
    body = {k: env[k] for k in ("key", "retrieved_at_utc", "result")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, allow_nan=False).encode()).hexdigest()


def _read(path, key):
    """Return the stored envelope, or raise ValueError/OSError if missing, corrupt or for another key."""
    env = json.loads(path.read_text(encoding="utf-8"))
    if env["key"] != key or not _valid_result(env["result"], key):
        raise ValueError("cache entry does not match request or schema")
    # Older entries have no checksum and must still pass all structural checks.
    if "jd_sha256" in env and env["jd_sha256"] != _jd_checksum(env):
        raise ValueError("JD cache checksum mismatch")
    if not _utc_ts(env["retrieved_at_utc"]):
        raise ValueError("invalid retrieved_at_utc")
    return env


def _write(path, env):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(env, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)  # atomic: a crash never leaves a half-written entry


def build_result_cached(company_name, cik_int, tag, unit, fiscal_year_end,
                        metric=None, content_class="real", mode="auto"):
    """Return (result, meta). result is exactly what build_result returns.

    meta = {"origin": "live"|"cache", "retrieved_at_utc": original fetch time, "cache_path": str,
            "mode": mode, "cache_error": str|None}
    """
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, got {mode!r}")
    key = {"company_name": company_name, "cik_int": cik_int, "tag": tag, "unit": unit,
           "fiscal_year_end": fiscal_year_end, "metric": metric, "content_class": content_class}
    path, err = _path(key), None
    if mode != "refresh":
        try:
            env = _read(path, key)
            return env["result"], {"origin": "cache", "retrieved_at_utc": env["retrieved_at_utc"],
                                   "cache_path": str(path), "mode": mode, "cache_error": None}
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError) as e:  # JSONDecodeError is a ValueError
            err = f"unusable cache entry ({type(e).__name__}: {e})"
    if mode == "offline":
        raise CacheMiss(f"no usable cache for {company_name} {fiscal_year_end} at {path}" + (f": {err}" if err else ""))
    jd_start = edgar_collector._jd_window_start(cik_int, tag, unit, fiscal_year_end, metric)
    if jd_start:
        result, captured = edgar_collector._collect(company_name, cik_int, tag, unit, fiscal_year_end,
                                                    metric, content_class, datetime.now)
    else:
        result = edgar_collector.build_result(company_name, cik_int, tag, unit, fiscal_year_end,
                                               metric=metric, content_class=content_class)
        captured = datetime.now(timezone.utc)
    now = captured.isoformat(timespec="seconds")
    # failed/empty extractions are returned to the caller but not cached, so a later run retries live
    if _valid_result(result, key):
        env = {"key": key, "retrieved_at_utc": now, "result": result}
        if jd_start:
            env["jd_sha256"] = _jd_checksum(env)
        _write(path, env)
    return result, {"origin": "live", "retrieved_at_utc": now, "cache_path": str(path),
                    "mode": mode, "cache_error": err}
