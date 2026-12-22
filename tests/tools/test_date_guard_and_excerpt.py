
"""Date-only review: all evidence inputs here are SYNTHETIC.
This adds one minimal date-suppression variation and checks excerpt/cache type compatibility.
The long-JD regression already exists in the retained final-acceptance suite.
"""
from pathlib import Path
import json, os
import pytest
from src.tools import html_extractor as hx
from src.tools import ownership_collector as oc
from src.tools import ownership_cache as cache

JD_SHORT = (
    "In September 2024, we acquired the Dada ordinary shares held by Walmart, "
    "and our ownership in Dada increased to 63.2% of Dada's issued and outstanding ordinary shares."
)
JD_LONG = JD_SHORT.replace(
    "Walmart, and",
    "Walmart, pursuant to an agreement containing customary closing conditions "
    "and other standard contractual provisions, and",
)
DADA_PREFIX = (
    "Dada Nexus Limited is the Company. "
    "Dada Nexus Limited today announces that JD.com has purchased all Dada shares held by Walmart. "
)
DADA_SIGNATURE = " SIGNATURES Dada Nexus Limited Date: September 16, 2024"
DADA_CURRENT = (
    "As a result of this transaction, JD.com has acquired all Dada shares from Walmart "
    "and beneficially owned approximately 63.2% of the Company's total ordinary shares outstanding."
)
HISTORICAL = (
    "In November 2022, JD.com beneficially owned approximately 52% of the Company's total ordinary shares "
    "after buying Dada shares from Walmart."
)
HISTORICAL_BOARD = HISTORICAL.replace("In November 2022, ", "In November 2022, after board approval, ")

@pytest.fixture(scope="session")
def record():
    rows = []
    yield rows
    dest = os.environ.get("CURRENT_DATE_TRACE")
    if dest:
        Path(dest).write_text(json.dumps(rows, indent=2), encoding="utf-8")

def collect(monkeypatch, jd, dada):
    mapping={hx.FILINGS["S01"]["url"]:jd, hx.FILINGS["S02"]["url"]:dada}
    monkeypatch.setattr(hx, "fetch_text", lambda url:mapping[url])
    monkeypatch.setattr(oc.time, "sleep", lambda *_:None)
    return oc.build_result(content_class="synthetic")

@pytest.mark.parametrize("case,jd,dada,success", [
    ("current_positive",JD_SHORT,DADA_PREFIX+DADA_CURRENT+DADA_SIGNATURE,True),
    ("explicit_history_control",JD_SHORT,DADA_PREFIX+HISTORICAL+DADA_SIGNATURE,False),
    ("explicit_history_with_board_approval",JD_SHORT,DADA_PREFIX+HISTORICAL_BOARD+DADA_SIGNATURE,False),
], ids=["current_positive", "explicit_history_control", "explicit_history_with_board_approval"])
def test_claim_date_is_not_erased_by_background_keyword(monkeypatch,record,case,jd,dada,success):
    result=collect(monkeypatch,jd,dada)
    raw=result["raw_data"][1]
    pat=hx.PATTERNS[0].search(dada)
    record.append({"case":case,"content_class":"synthetic","input":dada,
        "output":raw,"date_context":dada[max(0,pat.start()-150):pat.end()+150],
        "expected_success":success})
    assert result["raw_data"][0]["value"]==63.2 and not result["raw_data"][0]["error"]
    if success:
        assert raw["value"]==63.2 and raw["event_date"]=="2024-09-16" and not raw["error"],raw
    else:
        assert raw["value"] is None and raw["error"] and not raw.get("transaction_id"),raw

def test_previously_accepted_long_jd_claim_retains_date(monkeypatch,record):
    result=collect(monkeypatch,JD_LONG,DADA_PREFIX+DADA_CURRENT+DADA_SIGNATURE)
    raw=result["raw_data"][0]
    m=hx.PATTERNS[1].search(JD_LONG)
    record.append({"case":"existing_long_jd_regression","content_class":"synthetic","input":JD_LONG,
        "output":raw,"ownership_offset":m.start(),"date_context_start":max(0,m.start()-150),
        "date_context":JD_LONG[max(0,m.start()-150):m.end()+150]})
    assert raw["value"]==63.2 and not raw["error"] and raw["event_date"]=="2024-09",raw

def test_labeled_excerpt_is_string_and_cache_replays_all_spans(monkeypatch,tmp_path,record):
    jd=JD_SHORT
    dada=DADA_PREFIX+DADA_CURRENT+DADA_SIGNATURE
    collect(monkeypatch,jd,dada)  # Install text fetching stubs only.
    monkeypatch.setenv("OWNERSHIP_CACHE_DIR",str(tmp_path))
    first, meta=cache.build_result_cached(content_class="synthetic",mode="refresh")
    raw=first["raw_data"][1]
    assert isinstance(raw["excerpt"],str)
    assert "date_evidence" not in raw
    assert all(tag in raw["excerpt"] for tag in ("[OWNERSHIP]","[ANNOUNCEMENT]","[SIGNATURE]"))
    assert "today announces" in raw["excerpt"] and "Date: September 16, 2024" in raw["excerpt"]
    def forbidden(*a, **kw):
        pytest.fail("offline replay called the collector")
    monkeypatch.setattr(oc,"build_result",forbidden)
    replay,replay_meta=cache.build_result_cached(content_class="synthetic",mode="offline")
    assert replay==first
    assert replay_meta["origin"]=="cache"
    assert replay_meta["retrieved_at_utc"]==meta["retrieved_at_utc"]
    record.append({"case":"synthetic_labeled_excerpt_cache_roundtrip","first":first,
        "metadata":meta,"replay_identical":replay==first,"replay_metadata":replay_meta})
