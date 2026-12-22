"""Review-only attribution invariance checks. All input evidence is SYNTHETIC.
These reuse the previously reviewed wrong-owner cases and change only an
unrelated owner's name or the messenger verb. No production code is modified.
"""
import pytest
from src.tools import html_extractor as hx
from src.tools import ownership_collector as oc

JD = (
    "In September 2024, we acquired the Dada ordinary shares held by Walmart, "
    "and our ownership in Dada increased to 63.2% of Dada's issued and outstanding ordinary shares."
)
DADA = (
    "Dada Nexus Limited is the Company. On September 16, 2024, JD.com "
    "beneficially owned approximately 63.2% of the Company's total ordinary shares "
    "after buying Dada shares from Walmart."
)

def collect(monkeypatch, filing, text):
    mapping = {hx.FILINGS["S01"]["url"]: JD, hx.FILINGS["S02"]["url"]: DADA}
    mapping[hx.FILINGS[filing]["url"]] = text
    monkeypatch.setattr(hx, "fetch_text", lambda url: mapping[url])
    monkeypatch.setattr(oc.time, "sleep", lambda *_: None)
    return oc.build_result(content_class="synthetic")["raw_data"][0 if filing == "S01" else 1]

@pytest.mark.parametrize("owner", ["Alibaba", "Acme"], ids=["existing_named_owner", "same_case_renamed_owner"])
def test_acquirer_is_not_owner_of_other_companys_percentage(monkeypatch, owner):
    text = JD.replace("and our ownership in Dada", f"while {owner}'s ownership in Dada")
    raw = collect(monkeypatch, "S01", text)
    assert raw["value"] is None and raw["error"], raw
    assert not raw.get("transaction_id"), raw

@pytest.mark.parametrize("verb", ["announced", "reported"], ids=["existing_messenger_verb", "same_case_equivalent_verb"])
def test_messenger_is_not_owner(monkeypatch, verb):
    text = (
        "Dada Nexus Limited is the Company. On September 16, 2024, JD.com "
        f"{verb} that Walmart beneficially owned approximately 63.2% of the Company's "
        "total ordinary shares after a transaction."
    )
    raw = collect(monkeypatch, "S02", text)
    assert raw["value"] is None and raw["error"], raw
    assert not raw.get("transaction_id"), raw
