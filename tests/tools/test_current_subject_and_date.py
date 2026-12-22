
"""Diagnostic checks of existing owner, event and evidence-preservation requirements.
Every input here is synthetic. The genuine source-text probe is run separately.
"""
from copy import deepcopy
import pytest
from src.tools import html_extractor as hx
from src.tools import ownership_collector as oc
from src.tools import ownership_cache as cache

JD = ("In September 2024, we acquired all Dada ordinary shares held by Walmart, "
      "and our ownership in Dada increased to 63.2% of Dada's issued ordinary shares.")

VALID_CLAIM = (
    "As a result of this transaction, JD.com has acquired all Dada shares from Walmart "
    "and beneficially owned approximately 63.2% of the Company's total ordinary shares outstanding."
)

def document(claim, day="16"):
    return (
        'Dada Nexus Limited is the Company. '
        'Dada Nexus Limited today announces that JD.com has purchased all Dada shares held by Walmart. '
        + claim + f" SIGNATURES Dada Nexus Limited Date: September {day}, 2024"
    )

def collect(monkeypatch, dada):
    texts = {hx.FILINGS["S01"]["url"]: JD, hx.FILINGS["S02"]["url"]: dada}
    monkeypatch.setattr(hx, "fetch_text", lambda url: texts[url])
    monkeypatch.setattr(oc.time, "sleep", lambda *_: None)
    return oc.build_result(content_class="synthetic")

@pytest.mark.parametrize("day", ["16", "1 6"])
def test_valid_announcement_and_signature_are_supported(monkeypatch, day):
    result = collect(monkeypatch, document(VALID_CLAIM, day))
    raw = result["raw_data"][1]
    assert raw["value"] == 63.2 and raw["error"] is None, raw
    assert raw["event_date"] == "2024-09-16"
    assert raw["transaction_id"] == "walmart_dada_2024_09"

@pytest.mark.parametrize("verb", ["noted", "confirmed"])
def test_reporting_verb_does_not_change_the_owner(monkeypatch, verb):
    dada = (
        "Dada Nexus Limited is the Company. On September 16, 2024, "
        f"JD.com {verb} that Walmart beneficially owned approximately 63.2% "
        "of the Company's total ordinary shares after a transaction."
    )
    raw = collect(monkeypatch, dada)["raw_data"][1]
    assert raw["value"] is None and raw["error"] and not raw.get("transaction_id"), raw

def test_acquisition_subject_is_not_owner_in_later_while_clause(monkeypatch):
    dada = (
        "Dada Nexus Limited is the Company. On September 16, 2024, JD.com acquired "
        "some Dada ordinary shares while Walmart beneficially owned approximately 63.2% "
        "of the Company's total ordinary shares outstanding."
    )
    raw = collect(monkeypatch, dada)["raw_data"][1]
    assert raw["value"] is None and raw["error"] and not raw.get("transaction_id"), raw

def test_current_document_date_must_not_upgrade_historical_claim(monkeypatch):
    dada = (
        "Dada Nexus Limited is the Company. "
        "Dada Nexus Limited today announces a board appointment. "
        "In November 2022, JD.com beneficially owned approximately 52% "
        "of the Company's total ordinary shares after buying Dada shares from Walmart. "
        "SIGNATURES Dada Nexus Limited Date: September 16, 2024"
    )
    raw = collect(monkeypatch, dada)["raw_data"][1]
    assert raw["value"] is None and raw["error"] and not raw.get("transaction_id"), raw

def test_explicit_wrong_day_is_not_replaced_by_document_date(monkeypatch):
    dada = (
        "Dada Nexus Limited is the Company. Dada Nexus Limited today announces a board appointment. "
        "On September 6, 2024, JD.com beneficially owned approximately 52% "
        "of the Company's total ordinary shares after buying Dada shares from Walmart. "
        "SIGNATURES Dada Nexus Limited Date: September 16, 2024"
    )
    raw = collect(monkeypatch, dada)["raw_data"][1]
    # The original 6th must not be silently overwritten with 16th and marked as the target event.
    assert not (raw["value"] == 52.0 and raw["event_date"] == "2024-09-16"
                and raw.get("transaction_id") == "walmart_dada_2024_09" and not raw["error"]), raw
