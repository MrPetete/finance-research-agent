
"""Minimal variations of the already approved date-association requirements.
All inputs are synthetic. Fetching is replaced by supplied text; production code is unchanged.
"""
import json, os
from pathlib import Path
import pytest
from src.tools import html_extractor as hx
from src.tools import ownership_collector as oc

JD = (
    "In September 2024, we acquired all Dada ordinary shares held by Walmart, "
    "and our ownership in Dada increased to 63.2% of Dada's issued ordinary shares."
)
DEF = "Dada Nexus Limited is the Company. "
ANN = "Dada Nexus Limited today announces that JD.com has purchased all Dada shares held by Walmart. "
BOARD_ANN = "Dada Nexus Limited today announces a board appointment. "
SIG = " SIGNATURES Dada Nexus Limited Date: September 16, 2024"
CLAIM = (
    "As a result of this transaction, JD.com has acquired all Dada shares from Walmart "
    "and beneficially owned approximately 63.2% of the Company's total ordinary shares outstanding."
)
HISTORY = (
    "In November 2022, JD.com beneficially owned approximately 52% "
    "of the Company's total ordinary shares after buying Dada shares from Walmart"
)
PAST_AT_END = (
    "JD.com beneficially owned approximately 52% of the Company's total ordinary shares "
    "in November 2022 after buying Dada shares from Walmart."
)
REVERSE_BOARD_NOTE = "; September 16, 2024 is the date of an unrelated board meeting."

CASES = [
    ("connected_positive", DEF+ANN+CLAIM+SIG, True),
    ("separate_history_positive", DEF+"An unrelated warehouse opened in January 2020. "+ANN+CLAIM+SIG, True),
    ("historical_date_after_ownership_predicate", DEF+ANN+PAST_AT_END+SIG, False),
    ("same_board_date_statement_reordered", DEF+BOARD_ANN+HISTORY+REVERSE_BOARD_NOTE+SIG, False),
]

@pytest.fixture(scope="session")
def records():
    rows=[]
    yield rows
    path=os.environ.get("DATE_VARIATION_TRACE")
    if path: Path(path).write_text(json.dumps(rows,indent=2),encoding="utf-8")

def collect(monkeypatch, text):
    by_url={hx.FILINGS["S01"]["url"]:JD,hx.FILINGS["S02"]["url"]:text}
    monkeypatch.setattr(hx,"fetch_text",lambda url:by_url[url])
    monkeypatch.setattr(oc.time,"sleep",lambda *_:None)
    return oc.build_result(content_class="synthetic")

@pytest.mark.parametrize("name,text,success",CASES,ids=[c[0] for c in CASES])
def test_date_association_is_not_word_order_only(monkeypatch,records,name,text,success):
    out=collect(monkeypatch,text)
    raw=out["raw_data"][1]
    records.append({"case":name,"content_class":"synthetic","input":text,
                    "expected_success":success,"output":raw})
    jd=out["raw_data"][0]
    assert jd["value"]==63.2 and jd["event_date"]=="2024-09" and not jd["error"], jd
    if success:
        assert raw["value"]==63.2 and raw["event_date"]=="2024-09-16" and not raw["error"], raw
    else:
        assert raw["value"] is None and raw["error"] and not raw.get("transaction_id"), raw

def test_saved_evidence_retains_announcement_and_date_support(monkeypatch,records):
    text=DEF+ANN+CLAIM+SIG
    raw=collect(monkeypatch,text)["raw_data"][1]
    records.append({"case":"date_support_retained","content_class":"synthetic",
                    "input":text,"output":raw})
    assert raw["value"]==63.2 and not raw["error"],raw
    # Separate spans may be labelled, but the source text used for dating must survive.
    assert ANN.strip() in raw["excerpt"],raw
    assert "Date: September 16, 2024" in raw["excerpt"],raw
