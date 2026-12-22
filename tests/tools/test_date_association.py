"""Synthetic date-association checks. This review does not change production code.
All fixtures are synthetic, with SEC requests replaced by in-memory strings.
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
TX_ANNOUNCEMENT = (
    "Dada Nexus Limited today announces that JD.com has purchased all Dada shares held by Walmart. "
)
BOARD_ANNOUNCEMENT = "Dada Nexus Limited today announces a board appointment. "
SIGNATURE = " SIGNATURES Dada Nexus Limited Date: September 16, 2024"
CLAIM = (
    "As a result of this transaction, JD.com has acquired all Dada shares from Walmart "
    "and beneficially owned approximately 63.2% of the Company's total ordinary shares outstanding."
)
ASIDE_CLAIM = (
    "As a result of this transaction, JD.com, which opened a warehouse in January 2020, "
    "has acquired all Dada shares from Walmart and beneficially owned approximately 63.2% "
    "of the Company's total ordinary shares outstanding."
)
HISTORICAL = (
    "In November 2022, JD.com beneficially owned approximately 52% "
    "of the Company's total ordinary shares after buying Dada shares from Walmart"
)
WRONG_DAY = (
    "On September 6, 2024, JD.com beneficially owned approximately 52% "
    "of the Company's total ordinary shares after buying Dada shares from Walmart"
)
BOARD_NOTE = "; an unrelated board meeting is scheduled for September 16, 2024."
UNDATED_HISTORY = (
    "For historical reference, JD.com beneficially owned approximately 52% "
    "of the Company's total ordinary shares after buying Dada shares from Walmart."
)

# name, Dada text, expected success, explanatory purpose
CASES = [
    ("connected_announcement_positive",
     DEF + TX_ANNOUNCEMENT + CLAIM + SIGNATURE, True,
     "Connected purchase announcement and ownership clause, no local date."),
    ("separate_unrelated_history_positive",
     DEF + "An unrelated warehouse opened in January 2020. " + TX_ANNOUNCEMENT + CLAIM + SIGNATURE, True,
     "Unrelated history in a separate sentence must not invalidate target evidence."),
    ("same_sentence_unrelated_history_positive",
     DEF + TX_ANNOUNCEMENT + ASIDE_CLAIM + SIGNATURE, True,
     "January 2020 dates warehouse opening, not the post-purchase ownership."),
    ("historical_date_without_target_in_claim",
     DEF + BOARD_ANNOUNCEMENT + HISTORICAL + "." + SIGNATURE, False,
     "November 2022 claim cannot inherit an unrelated current signature."),
    ("wrong_day_without_target_in_claim",
     DEF + BOARD_ANNOUNCEMENT + WRONG_DAY + "." + SIGNATURE, False,
     "September 6 must not become September 16."),
    ("historical_claim_with_unrelated_exact_day",
     DEF + BOARD_ANNOUNCEMENT + HISTORICAL + BOARD_NOTE + SIGNATURE, False,
     "Board meeting's exact date must not override November 2022 ownership."),
    ("wrong_day_claim_with_unrelated_exact_day",
     DEF + BOARD_ANNOUNCEMENT + WRONG_DAY + BOARD_NOTE + SIGNATURE, False,
     "Board meeting's exact date must not overwrite ownership's stated September 6."),
    ("unrelated_announcement_cannot_date_undated_history",
     DEF + BOARD_ANNOUNCEMENT + UNDATED_HISTORY + SIGNATURE, False,
     "A current board announcement does not date an undated historical ownership note."),
]

def collect(monkeypatch, dada):
    texts = {hx.FILINGS["S01"]["url"]: JD, hx.FILINGS["S02"]["url"]: dada}
    monkeypatch.setattr(hx, "fetch_text", lambda url: texts[url])
    monkeypatch.setattr(oc.time, "sleep", lambda *_: None)
    return oc.build_result(content_class="synthetic")

@pytest.fixture(scope="session")
def records():
    rows = []
    yield rows
    output = os.environ.get("REVIEW_TRACE_OUTPUT")
    if output:
        Path(output).write_text(json.dumps(rows, indent=2), encoding="utf-8")

@pytest.mark.parametrize("name,text,success,reason", CASES, ids=[c[0] for c in CASES])
def test_date_support_is_attached_to_selected_fact(monkeypatch, records, name, text, success, reason):
    result = collect(monkeypatch, text)
    raw = result["raw_data"][1]
    records.append({"name":name,"content_class":"synthetic","input":text,
                    "expected_success":success,"reason":reason,"actual":raw})
    jd=result["raw_data"][0]
    assert jd["value"] == 63.2 and jd["error"] is None and jd["event_date"] == "2024-09", jd
    if success:
        assert raw["value"] == 63.2 and raw["error"] is None, raw
        assert raw["event_date"] == "2024-09-16", raw
        assert raw["transaction_id"] == "walmart_dada_2024_09", raw
    else:
        assert raw["value"] is None and raw["error"] and not raw.get("transaction_id"), raw
