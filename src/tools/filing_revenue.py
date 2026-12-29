"""Additive review candidate. One reviewed annual observation per call.

No registration in the application. Default offline. Never infer a current figure,
independent verification, or an ownership observation from this data.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import re

from src.tools import edgar_cache as cache, edgar_collector as edgar
from src.tools.sec_ua import check_content_class
from src.tools.company_directory import BABA_NAMES, baba_registrant

CONCEPTS = ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet")
PUBLISHER = "U.S. Securities and Exchange Commission / EDGAR"


@dataclass(frozen=True)
class Filing:
    name: str
    cik: int
    start: str
    end: str
    report_end: str
    accession: str
    filed: str
    document: str

    @property
    def url(self):
        path = self.accession.replace("-", "")
        return f"https://www.sec.gov/Archives/edgar/data/{self.cik}/{path}/{self.document}"


# Pinned evidence windows, not a latest-year resolver. Values come only from XBRL.
ALIBABA = Filing("Alibaba Group Holding Limited", 1577552, "2024-04-01", "2025-03-31",
                 "2025-03-31", "0000950170-25-090161", "2025-06-26", "baba-20250331.htm")
BAIDU = Filing("Baidu, Inc.", 1329099, "2025-01-01", "2025-12-31",
               "2025-12-31", "0001193125-26-109289", "2026-03-17", "d38065d20f.htm")
# JD profiles are solely for regression and evidence review. Never route JD queries here.
JD24, JD25 = (Filing("JD.com, Inc.", 1549802, f"{year}-01-01", f"{year}-12-31",
                      "2025-12-31", "0001193125-26-157870", "2026-04-16", "d53690d20f.htm")
              for year in (2024, 2025))
ALIASES = {"alibaba": ALIBABA, "baba": ALIBABA, **{name.casefold(): ALIBABA for name in BABA_NAMES},
           "baidu": BAIDU, "bidu": BAIDU, BAIDU.name.casefold(): BAIDU}


class EvidenceError(ValueError):
    """Review required. Do not publish a partial or guessed observation."""


def _require(condition, field):
    if not condition:
        raise EvidenceError(field)


def _name(s):
    return re.sub("[^a-z0-9]", "", s.casefold()) if isinstance(s, str) else ""


def _match(p, submissions, facts):
    for payload, key in ((submissions, "name"), (facts, "entityName")):
        cik = str(payload.get("cik", ""))
        _require(re.fullmatch("[0-9]{1,10}", cik) and int(cik) == p.cik, "issuer CIK")
        if p == ALIBABA:
            _require(baba_registrant(payload.get(key)), "registrant name")
        else:
            _require(_name(payload.get(key)) == _name(p.name), "registrant name")
    recent = submissions["filings"]["recent"]
    _require(recent["accessionNumber"].count(p.accession) == 1, "missing or duplicate submission")
    _require(edgar.find_filing(submissions, p.accession) ==
             dict(form="20-F", period=p.report_end, filed=p.filed, doc=p.document),
             "form, filing date, report period or primary document")
    for form, end in zip(recent["form"], recent["reportDate"], strict=True):
        _require(not (form == "20-F/A" and end == p.report_end), "review amendment first")
    matches = []
    for tag in CONCEPTS:
        rows = facts["facts"]["us-gaap"].get(tag, {}).get("units", {}).get("CNY", [])
        for row in rows:
            if row.get("end") != p.end or row.get("start") != p.start or row.get("fp") != "FY":
                continue
            _require(row.get("form") != "20-F/A", "review amended fact")
            if row.get("accn") != p.accession:
                continue
            _require(row.get("filed") == p.filed and row.get("form") == "20-F", "fact filing identity")
            _require(cache._number(row.get("val")) and row["val"] > 0, "annual revenue amount")
            matches.append((tag, row))
    _require(len(matches) == 1, "missing or ambiguous annual revenue concept")
    return matches[0]


def _key(p, kind):
    return dict(company_name=p.name, cik_int=p.cik, fiscal_year_end=p.end, start=p.start,
                metric="Revenue", unit="CNY", accession=p.accession, content_class=kind,
                schema="w3-filing-v1")


def _source(p, kind):
    return dict(source_id="S01", origin_id="edgar:20f:" + p.accession, publisher=PUBLISHER,
                document_type="20-F", accession_number=p.accession, filing_date=p.filed,
                reporting_period_end=p.end, event_date=None, currency="CNY", entity_name=p.name,
                cik=str(p.cik), url=p.url, content_class=kind, acquisition_mode="edgar-api",
                use_basis="Issuer annual filing on SEC EDGAR" if kind == "real" else "Synthetic test input")


def _result(p, kind, tag, value, label, retrieved):
    source = dict(_source(p, kind), retrieved_at=retrieved)
    point = dict(source_id="S01", extraction_method="xbrl", metric="Revenue", unit="CNY",
                 xbrl_tag=tag, value=value, value_millions=round(value / 1_000_000),
                 fiscal_year_start=p.start, fiscal_year_end=p.end, event_date=None,
                 accession_number=p.accession, form="20-F", filed=p.filed, error=None, label=label)
    return dict(company=p.name, sources=[source], raw_data=[point])


def _validate(p, kind, result, stamp):
    r, = result["raw_data"]
    s, = result["sources"]
    tag = r["xbrl_tag"]
    _require(cache._utc_ts(stamp) and s["retrieved_at"] == stamp[:10], "original retrieval time")
    _require(tag in CONCEPTS and cache._valid_result(result, dict(_key(p, kind), tag=tag)),
             "cache key or schema")
    _require(r["value"] > 0 and result == _result(p, kind, tag, r["value"], r["label"], stamp[:10]),
             "observation or filing mismatch")


def _digest(envelope):
    return hashlib.sha256(json.dumps(envelope, sort_keys=True, allow_nan=False).encode()).hexdigest()


def collect(p, *, mode="offline", content_class="real"):
    """Use a separate key in EDGAR_CACHE_DIR. Refresh is explicit and fail-closed.

    Synthetic calls require the test harness to replace both transport functions.
    No unvalidated response replaces a good entry. Never fall back to live on a miss.
    """
    _require(p in (ALIBABA, BAIDU, JD24, JD25), "unknown profile")
    _require(mode in ("refresh", "offline"), "select refresh or offline explicitly")
    check_content_class(content_class)
    key = _key(p, content_class)
    path = cache._path(key)
    if mode == "offline":
        try:
            env = json.loads(path.read_text(encoding="utf-8"))
            digest = env.pop("digest")
            _require(env["key"] == key and _digest(env) == digest, "cache integrity")
            result, stamp = env["result"], env["retrieved_at_utc"]
            _validate(p, content_class, result, stamp)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
            raise cache.CacheMiss("No validated annual observation for this profile") from exc
        origin = "cache"
    else:
        submissions = edgar.get_submissions(p.cik)
        facts = edgar.get_companyfacts(p.cik)
        try:
            tag, row = _match(p, submissions, facts)
            stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            label = facts["facts"]["us-gaap"][tag].get("label")
            result = _result(p, content_class, tag, row["val"], label, stamp[:10])
            _validate(p, content_class, result, stamp)
        except EvidenceError:
            raise
        except (TypeError, ValueError, KeyError, AttributeError, IndexError, OverflowError) as exc:
            raise EvidenceError("unusable annual payload") from exc
        env = dict(key=key, retrieved_at_utc=stamp, result=result)
        cache._write(path, dict(env, digest=_digest(env)))
        origin = "live"
    return result, {"origin": origin, "retrieved_at_utc": stamp, "mode": mode,
                    "cache_path": str(path), "cache_error": None}


def revenue_only(company, ticker=None, mode=None, *, content_class="real"):
    """Return the existing (research, provenance) tuple. No ownership or JD fallback."""
    query = company.strip().casefold()
    p = ALIASES.get(query)
    # This lower-level entry has no directory. Never infer a listing from the shared SEC name.
    hint = ticker.strip().upper() if isinstance(ticker, str) else None
    expected = {ALIBABA: "BABA", BAIDU: "BIDU"}.get(p)
    if (p is None or (ticker is not None and hint != expected)
            or (query == "alibaba group holding ltd" and hint != "BABA")):
        return {"company": company, "sources": [], "raw_data": []}, None
    selected = "offline" if mode is None else mode
    _require(selected in ("auto", "offline", "refresh"), "invalid mode")
    # Candidates are opt-in. Auto is cache-only until live integration review.
    actual = "refresh" if selected == "refresh" else "offline"
    try:
        result, m = collect(p, mode=actual, content_class=content_class)
    except cache.CacheMiss:
        result = {"company": p.name, "sources": [], "raw_data": []}
        obs = dict(origin=None, retrieved_at_utc=None)
        by_source = {}
    else:
        obs = dict(origin=m["origin"], retrieved_at_utc=m["retrieved_at_utc"])
        by_source = {"S01": obs}
    return result, dict(obs, mode=selected, by_source=by_source,
                        coverage=dict(revenue_available=bool(by_source), ownership_usable=0))
